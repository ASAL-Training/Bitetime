from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from apps.orders.models import Order, OrderItem
from apps.orders.services import place_order

from .conftest import client_for

URL = "/api/v1/orders/"


def order_body(table, *lines, notes=None):
    body = {
        "table_number": table,
        "items": [{"menu_item": dish.id, "quantity": qty} for dish, qty in lines],
    }
    if notes is not None:
        body["notes"] = notes
    return body


@pytest.mark.django_db
def test_customer_places_an_order(alice, pizza, soup):
    response = client_for(alice).post(
        URL, order_body(5, (pizza, 2), (soup, 1), notes="No onions"), format="json"
    )

    assert response.status_code == 201, response.json()
    data = response.json()
    assert data["customer"] == "alice"
    assert data["table_number"] == 5
    assert data["status"] == "PLACED"
    assert data["notes"] == "No onions"
    assert data["items"] == [
        {
            "menu_item_id": pizza.id,
            "name": "Pizza",
            "quantity": 2,
            "special_instructions": "",
            "unit_price_at_time": "9.50",
            "line_total": "19.00",
        },
        {
            "menu_item_id": soup.id,
            "name": "Soup",
            "quantity": 1,
            "special_instructions": "",
            "unit_price_at_time": "4.25",
            "line_total": "4.25",
        },
    ]
    assert data["total"] == "23.25"
    assert Order.objects.get().customer == alice


@pytest.mark.django_db
def test_each_dish_can_have_special_instructions(alice, chef, pizza, soup):
    body = order_body(5, (pizza, 1), (soup, 1))
    body["items"][0]["special_instructions"] = "No onions"
    response = client_for(alice).post(URL, body, format="json")

    assert response.status_code == 201, response.json()
    # The chef sees them on the right dish.
    order = client_for(chef).get(f"{URL}{response.json()['id']}/").json()
    assert {line["name"]: line["special_instructions"] for line in order["items"]} == {
        "Pizza": "No onions",
        "Soup": "",
    }

    body = order_body(6, (soup, 1))
    body["items"][0]["special_instructions"] = "x" * 256
    assert client_for(alice).post(URL, body, format="json").status_code == 400


@pytest.mark.django_db
def test_price_is_kept_when_the_menu_price_changes(alice, pizza):
    order = place_order(customer=alice, table_number=1, items=[{"menu_item": pizza, "quantity": 1}])

    pizza.price = Decimal("12.00")
    pizza.save()

    line = OrderItem.objects.get(order=order)
    assert line.unit_price_at_time == Decimal("9.50")
    assert order.total == Decimal("9.50")


@pytest.mark.django_db
def test_unavailable_dish_rejects_the_whole_order(alice, pizza, soup):
    soup.is_available = False
    soup.save()

    response = client_for(alice).post(URL, order_body(5, (pizza, 1), (soup, 1)), format="json")

    assert response.status_code == 409
    error = response.json()["error"]
    assert error["code"] == "item_unavailable"
    assert error["message"] == "Not available right now: Soup."
    assert error["details"] == {"menu_items": [soup.id]}
    assert not Order.objects.exists()
    assert not OrderItem.objects.exists()


@pytest.mark.django_db
def test_only_customers_can_place_orders(waiter, chef, pizza):
    for user in (waiter, chef):
        response = client_for(user).post(URL, order_body(1, (pizza, 1)), format="json")
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "permission_denied"

    assert APIClient().post(URL, order_body(1, (pizza, 1)), format="json").status_code == 401
    assert not Order.objects.exists()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "body, field",
    [
        ({"table_number": 1, "items": []}, "items"),
        ({"table_number": 1}, "items"),
        ({"items": [{"menu_item": "PIZZA", "quantity": 1}]}, "table_number"),
        ({"table_number": 1, "items": [{"menu_item": 9999, "quantity": 1}]}, "items"),
        ({"table_number": 1, "items": [{"menu_item": "PIZZA", "quantity": 0}]}, "items"),
        ({"table_number": 1, "items": [{"menu_item": "PIZZA", "quantity": 21}]}, "items"),
        ({"table_number": 0, "items": [{"menu_item": "PIZZA", "quantity": 1}]}, "table_number"),
        ({"table_number": 21, "items": [{"menu_item": "PIZZA", "quantity": 1}]}, "table_number"),
    ],
    ids=[
        "no-items",
        "items-missing",
        "table-missing",
        "unknown-dish",
        "zero-quantity",
        "too-many",
        "table-0",
        "table-too-high",
    ],
)
def test_bad_order_input(alice, pizza, body, field):
    # "PIZZA" stands for the id of the pizza created by the fixture.
    for line in body.get("items", []):
        if line["menu_item"] == "PIZZA":
            line["menu_item"] = pizza.id

    response = client_for(alice).post(URL, body, format="json")

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_error"
    assert field in response.json()["error"]["details"]
    assert not Order.objects.exists()


@pytest.mark.django_db
def test_same_dish_twice_is_rejected(alice, pizza):
    response = client_for(alice).post(URL, order_body(1, (pizza, 1), (pizza, 2)), format="json")
    assert response.status_code == 400
    assert response.json()["error"]["details"]["items"] == [
        "List each dish once and use quantity for more than one."
    ]


@pytest.mark.django_db
def test_table_number_limit_comes_from_settings(alice, pizza, settings):
    settings.TABLE_COUNT = 30
    response = client_for(alice).post(URL, order_body(25, (pizza, 1)), format="json")
    assert response.status_code == 201
