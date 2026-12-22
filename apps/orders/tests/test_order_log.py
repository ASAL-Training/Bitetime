import logging

import pytest

from apps.orders.exceptions import InvalidTransition, TableOccupied
from apps.orders.models import Order
from apps.orders.services import change_status, place_order


@pytest.fixture
def events(caplog, django_capture_on_commit_callbacks):
    """Run a function as if its transaction was saved; return what was logged about orders."""
    caplog.set_level(logging.INFO)

    def run(function, **kwargs):
        caplog.clear()
        with django_capture_on_commit_callbacks(execute=True):
            function(**kwargs)
        return [(r.message, r.data) for r in caplog.records if r.name == "bitetime.orders"]

    return run


@pytest.mark.django_db
def test_placing_an_order_is_logged(events, alice, pizza):
    logged = events(
        place_order, customer=alice, table_number=4, items=[{"menu_item": pizza, "quantity": 2}]
    )
    data = {
        "order_id": Order.objects.get().pk,
        "user_id": alice.pk,
        "username": "alice",
        "table_number": 4,
        "dishes": 1,
    }
    assert logged == [("order_placed", data)]


@pytest.mark.django_db
def test_status_change_is_logged_with_who_did_it(events, alice, waiter):
    order = Order.objects.create(customer=alice, table_number=1)
    logged = events(change_status, order_id=order.pk, new_status="QUEUED", user=waiter)
    data = {
        "order_id": order.pk,
        "user_id": waiter.pk,
        "username": "waiter",
        "from_status": "PLACED",
        "to_status": "QUEUED",
    }
    assert logged == [("order_status_changed", data)]


@pytest.mark.django_db
def test_refused_actions_are_not_logged_as_events(events, alice, waiter, pizza, caplog):
    order = Order.objects.create(customer=alice, table_number=1)
    items = [{"menu_item": pizza, "quantity": 1}]

    with pytest.raises(InvalidTransition):
        events(change_status, order_id=order.pk, new_status="SERVED", user=waiter)
    with pytest.raises(TableOccupied):
        events(place_order, customer=alice, table_number=1, items=items)

    assert not [r for r in caplog.records if r.name == "bitetime.orders"]
