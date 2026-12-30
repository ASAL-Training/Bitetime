import pytest
from rest_framework.test import APIClient

from apps.orders.models import Order

from .conftest import client_for

Status = Order.Status

# endpoint -> (status needed before, status after, who may do it, timestamp that is filled in)
STEPS = {
    "queue": (Status.PLACED, Status.QUEUED, "waiter", "queued_at"),
    "start-prep": (Status.QUEUED, Status.IN_PREP, "chef", "prep_started_at"),
    "mark-ready": (Status.IN_PREP, Status.READY, "chef", "ready_at"),
    "serve": (Status.READY, Status.SERVED, "waiter", "served_at"),
}
TIMESTAMPS = [step[3] for step in STEPS.values()]

VALID = [(endpoint, step[0]) for endpoint, step in STEPS.items()]
INVALID = [
    (endpoint, status) for endpoint, step in STEPS.items() for status in Status if status != step[0]
]


@pytest.fixture
def staff(waiter, chef):
    return {"waiter": client_for(waiter), "chef": client_for(chef)}


def patch(client, order_id, endpoint):
    return client.patch(f"/api/v1/orders/{order_id}/{endpoint}/")


@pytest.mark.django_db
@pytest.mark.parametrize("endpoint, before", VALID)
def test_valid_step(staff, alice, endpoint, before):
    _, after, role, timestamp = STEPS[endpoint]
    order = Order.objects.create(customer=alice, table_number=1, status=before)

    response = patch(staff[role], order.id, endpoint)

    assert response.status_code == 200, response.json()
    assert response.json()["status"] == after
    order.refresh_from_db()
    assert order.status == after
    # Only the time of this step is filled in.
    assert [name for name in TIMESTAMPS if getattr(order, name)] == [timestamp]


@pytest.mark.django_db
@pytest.mark.parametrize("endpoint, before", INVALID)
def test_every_other_step_is_refused(staff, alice, endpoint, before):
    _, after, role, _ = STEPS[endpoint]
    order = Order.objects.create(customer=alice, table_number=1, status=before)

    response = patch(staff[role], order.id, endpoint)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "invalid_transition"
    assert response.json()["error"]["details"] == {
        "current_status": before,
        "requested_status": after,
    }
    order.refresh_from_db()
    assert order.status == before
    assert not any(getattr(order, name) for name in TIMESTAMPS)


@pytest.mark.django_db
@pytest.mark.parametrize("endpoint, before", VALID)
def test_wrong_role_is_refused(staff, alice, endpoint, before):
    role = STEPS[endpoint][2]
    other_staff = staff["chef" if role == "waiter" else "waiter"]
    order = Order.objects.create(customer=alice, table_number=1, status=before)

    response = patch(other_staff, order.id, endpoint)
    assert response.status_code == 403
    assert response.json()["error"]["message"] == f"Only a {role} can do this."

    # Not even the customer who placed the order can move it.
    assert patch(client_for(alice), order.id, endpoint).status_code == 403
    assert patch(APIClient(), order.id, endpoint).status_code == 401
    order.refresh_from_db()
    assert order.status == before


@pytest.mark.django_db
def test_unknown_order_is_404(staff):
    assert patch(staff["waiter"], 9999, "queue").status_code == 404


@pytest.mark.django_db
def test_full_flow_from_order_to_free_table(staff, alice, bob, pizza):
    body = {"table_number": 2, "items": [{"menu_item": pizza.id, "quantity": 1}]}
    order_id = client_for(alice).post("/api/v1/orders/", body, format="json").json()["id"]

    for endpoint, (_, after, role, _) in STEPS.items():
        assert patch(staff[role], order_id, endpoint).json()["status"] == after

    order = Order.objects.get(pk=order_id)
    times = [getattr(order, name) for name in TIMESTAMPS]
    assert times == sorted(times)
    # Served: it leaves the queue and the table can be used again.
    assert staff["waiter"].get("/api/v1/orders/").json()["count"] == 0
    assert client_for(bob).post("/api/v1/orders/", body, format="json").status_code == 201
