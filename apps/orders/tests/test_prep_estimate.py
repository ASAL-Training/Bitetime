from datetime import datetime, timedelta, timezone

import pytest

from apps.orders.models import Order, OrderItem
from apps.orders.services import change_status

from .conftest import client_for

Status = Order.Status
NOON = datetime(2026, 12, 22, 12, 0, tzinfo=timezone.utc)


@pytest.fixture
def clock(monkeypatch):
    """A clock that stands still at 12:00 until a test moves it: clock(minutes=5) -> 12:05."""

    def set_time(minutes=0):
        now = NOON + timedelta(minutes=minutes)
        monkeypatch.setattr("django.utils.timezone.now", lambda: now)

    set_time()
    return set_time


@pytest.fixture
def start(alice, chef):
    """Create a QUEUED order with these dishes, start cooking it and return it."""

    def start_order(table, *dishes, quantity=1):
        order = queued(alice, table, *dishes, quantity=quantity)
        return change_status(order_id=order.pk, new_status=Status.IN_PREP, user=chef)

    return start_order


def queued(customer, table, *dishes, quantity=1):
    order = Order.objects.create(customer=customer, table_number=table, status=Status.QUEUED)
    for dish in dishes:
        OrderItem.objects.create(
            order=order, menu_item=dish, quantity=quantity, unit_price_at_time=dish.price
        )
    return order


def at(minutes):
    return NOON + timedelta(minutes=minutes)


# The fixtures: pizza takes 15 minutes, soup takes 3.


@pytest.mark.django_db
def test_empty_kitchen_uses_the_longest_dish(clock, start, pizza, soup):
    # Dishes cook side by side: 15, not 15 + 3. The quantity doesn't matter either.
    assert start(1, pizza, soup, quantity=3).estimated_ready_at == at(15)


@pytest.mark.django_db
def test_backlog_is_added_and_not_counted_twice(clock, start, pizza, soup):
    assert start(1, pizza).estimated_ready_at == at(15)
    clock(minutes=5)
    # 12:05 + 3 for the soup + 10 left on the pizza
    assert start(2, soup).estimated_ready_at == at(18)
    # 12:05 + 15 + 13 left until both others are done (not 10 + 13)
    assert start(3, pizza).estimated_ready_at == at(33)


@pytest.mark.django_db
def test_late_orders_do_not_make_the_backlog_negative(clock, start, pizza, soup):
    start(1, pizza)
    clock(minutes=60)  # the pizza should have been ready 45 minutes ago
    assert start(2, soup).estimated_ready_at == at(63)


@pytest.mark.django_db
def test_only_orders_being_cooked_count(clock, start, alice, pizza, soup):
    queued(alice, 1, pizza)
    for table, status in [(2, Status.READY), (3, Status.SERVED)]:
        done = start(table, pizza)
        Order.objects.filter(pk=done.pk).update(status=status)

    assert start(4, soup).estimated_ready_at == at(3)


@pytest.mark.django_db
def test_estimate_appears_in_the_api_when_cooking_starts(clock, alice, chef, pizza):
    order = queued(alice, 1, pizza)
    url = f"/api/v1/orders/{order.pk}/"
    assert client_for(alice).get(url).json()["estimated_ready_at"] is None

    response = client_for(chef).patch(f"{url}start-prep/")
    assert response.json()["estimated_ready_at"] == "2026-12-22T12:15:00Z"

    # Later steps keep the estimate, so it can be compared with the real ready_at.
    clock(minutes=20)
    data = client_for(chef).patch(f"{url}mark-ready/").json()
    assert data["estimated_ready_at"] == "2026-12-22T12:15:00Z"
    assert data["ready_at"] == "2026-12-22T12:20:00Z"
