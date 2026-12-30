from datetime import datetime, timedelta, timezone
from io import StringIO

import pytest
from django.core.management import CommandError, call_command

from apps.orders.models import Order, OrderItem

NOON = datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)


def at(minutes):
    return NOON + timedelta(minutes=minutes)


def run(**options):
    out = StringIO()
    call_command("calculate_kitchen_capacity", stdout=out, no_color=True, **options)
    return out.getvalue()


@pytest.fixture
def busy_kitchen(monkeypatch, alice, pizza, soup):
    """It is 12:00. Pizza (15 min) is made in the oven, soup (3 min) on the stove."""
    monkeypatch.setattr("django.utils.timezone.now", lambda: NOON)
    for dish, station in [(pizza, "oven"), (soup, "stove")]:
        dish.station = station
        dish.save()

    def order(table, status, dishes, **times):
        created = Order.objects.create(customer=alice, table_number=table, status=status, **times)
        for dish, quantity in dishes:
            OrderItem.objects.create(
                order=created, menu_item=dish, quantity=quantity, unit_price_at_time=1
            )

    # waited 4 minutes, 10 minutes left
    order(
        1,
        "IN_PREP",
        [(pizza, 2), (soup, 1)],
        queued_at=at(-9),
        prep_started_at=at(-5),
        estimated_ready_at=at(10),
    )
    # waited 2 minutes, should have been ready a minute ago
    order(
        2,
        "IN_PREP",
        [(soup, 1)],
        queued_at=at(-6),
        prep_started_at=at(-4),
        estimated_ready_at=at(-1),
    )
    # has been waiting for 12 minutes
    order(3, "QUEUED", [(pizza, 3)], queued_at=at(-12))
    # Not in the kitchen, so these must not count.
    order(4, "PLACED", [(pizza, 20)])
    order(5, "READY", [(pizza, 20)], queued_at=at(-90), prep_started_at=at(-30))
    order(6, "SERVED", [(pizza, 20)], queued_at=at(-90), prep_started_at=at(-30))


@pytest.mark.django_db
def test_report(busy_kitchen):
    output = run()
    assert "(QUEUED):   1\n" in output
    assert "(IN_PREP):  2, 1 late" in output
    assert "backlog:           10.0 min" in output
    assert "delay:        6.0 min" in output  # (4 + 2 + 12) / 3
    lines = [line.split() for line in output.splitlines()]
    assert ["Oven", "75", "min", "OVERLOADED"] in lines  # (2 + 3) x 15
    assert ["Stove", "6", "min"] in lines  # 2 x 3
    assert "Bottleneck: Oven" in output


@pytest.mark.django_db
def test_limit_decides_what_is_overloaded(busy_kitchen):
    assert "OVERLOADED" not in run(limit=75)  # exactly at the limit is still fine
    assert run(limit=5).count("OVERLOADED") == 2
    with pytest.raises(CommandError):
        run(limit=0)


@pytest.mark.django_db
def test_empty_kitchen():
    output = run()
    assert "The kitchen is free." in output
    assert "delay:        0.0 min" in output
