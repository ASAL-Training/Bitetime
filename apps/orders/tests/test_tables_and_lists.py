import pytest
from django.db import IntegrityError, transaction
from rest_framework.test import APIClient

from apps.orders.models import Order
from apps.orders.services import place_order

from .conftest import client_for

URL = "/api/v1/orders/"


def order(customer, table, dish, status=Order.Status.PLACED):
    created = place_order(
        customer=customer, table_number=table, items=[{"menu_item": dish, "quantity": 1}]
    )
    if status != Order.Status.PLACED:
        Order.objects.filter(pk=created.pk).update(status=status)
    return created


def ids(response):
    assert response.status_code == 200, response.json()
    return [o["id"] for o in response.json()["results"]]


# Table check-in


@pytest.mark.django_db
def test_table_with_an_active_order_is_taken(alice, bob, pizza):
    order(alice, 3, pizza)

    response = client_for(bob).post(
        URL, {"table_number": 3, "items": [{"menu_item": pizza.id, "quantity": 1}]}, format="json"
    )

    assert response.status_code == 409
    error = response.json()["error"]
    assert error["code"] == "table_occupied"
    assert error["message"] == "This table already has an active order."
    assert error["details"] == {"table_number": 3}
    assert Order.objects.count() == 1


@pytest.mark.django_db
@pytest.mark.parametrize("status", ["QUEUED", "IN_PREP", "READY"])
def test_table_stays_taken_until_the_order_is_served(alice, bob, pizza, status):
    order(alice, 3, pizza, status=status)
    response = client_for(bob).post(
        URL, {"table_number": 3, "items": [{"menu_item": pizza.id, "quantity": 1}]}, format="json"
    )
    assert response.status_code == 409


@pytest.mark.django_db
def test_table_is_free_again_after_serving(alice, bob, pizza):
    order(alice, 3, pizza, status=Order.Status.SERVED)
    response = client_for(bob).post(
        URL, {"table_number": 3, "items": [{"menu_item": pizza.id, "quantity": 1}]}, format="json"
    )
    assert response.status_code == 201


@pytest.mark.django_db
def test_database_also_blocks_two_active_orders_on_one_table(alice, bob):
    """Safety net for two orders at the same moment, when the check in the code can't see both."""
    Order.objects.create(customer=alice, table_number=7)
    with pytest.raises(IntegrityError), transaction.atomic():
        Order.objects.create(customer=bob, table_number=7)
    # Served orders don't count, so a table can have many of them.
    Order.objects.create(customer=bob, table_number=8, status=Order.Status.SERVED)
    Order.objects.create(customer=bob, table_number=8, status=Order.Status.SERVED)


# Listing orders


@pytest.mark.django_db
def test_customer_sees_only_their_own_orders_newest_first(alice, bob, pizza):
    first = order(alice, 1, pizza, status=Order.Status.SERVED)
    second = order(alice, 2, pizza)
    order(bob, 3, pizza)

    assert ids(client_for(alice).get(URL)) == [second.id, first.id]


@pytest.mark.django_db
@pytest.mark.parametrize("staff", ["waiter", "chef"])
def test_staff_see_the_active_queue_oldest_first(request, alice, bob, pizza, staff):
    order(alice, 1, pizza, status=Order.Status.SERVED)
    older = order(alice, 2, pizza, status=Order.Status.IN_PREP)
    newer = order(bob, 3, pizza)

    user = request.getfixturevalue(staff)
    assert ids(client_for(user).get(URL)) == [older.id, newer.id]


@pytest.mark.django_db
def test_order_detail_rules(alice, bob, waiter, pizza):
    alices = order(alice, 1, pizza)
    url = f"{URL}{alices.id}/"

    assert client_for(alice).get(url).status_code == 200
    assert client_for(waiter).get(url).status_code == 200
    # Someone else's order looks like it doesn't exist.
    response = client_for(bob).get(url)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


@pytest.mark.django_db
def test_orders_need_login():
    assert APIClient().get(URL).status_code == 401
