from datetime import timedelta

import pytest
from django.core import mail
from django.utils import timezone

from apps.orders import notifications, tasks
from apps.orders.models import Order, OrderItem
from apps.orders.services import mark_due_orders_ready

from .conftest import client_for

Status = Order.Status


def make_order(customer, table, status=Status.IN_PREP, due_in=None):
    """due_in: minutes until the estimated time, negative when it has passed."""
    due = None if due_in is None else timezone.now() + timedelta(minutes=due_in)
    return Order.objects.create(
        customer=customer, table_number=table, status=status, estimated_ready_at=due
    )


# The timer


@pytest.mark.django_db
def test_only_orders_whose_time_has_passed_become_ready(alice):
    due = make_order(alice, 1, due_in=-1)
    others = [
        make_order(alice, 2, due_in=5),
        make_order(alice, 3, due_in=None),
        make_order(alice, 4, status=Status.QUEUED, due_in=-1),
        make_order(alice, 5, status=Status.SERVED, due_in=-1),
    ]
    before = [order.status for order in others]

    assert mark_due_orders_ready() == 1

    due.refresh_from_db()
    assert due.status == Status.READY
    assert due.ready_at is not None
    for order in others:
        order.refresh_from_db()
    assert [order.status for order in others] == before
    assert mark_due_orders_ready() == 0  # nothing left to do


@pytest.mark.django_db
def test_order_moved_by_the_chef_at_the_same_moment_is_skipped(alice, monkeypatch):
    first, second = make_order(alice, 1, due_in=-2), make_order(alice, 2, due_in=-1)
    from apps.orders import services

    real_move = services.move_order

    def chef_was_faster(order_id, new_status, user):
        if order_id == first.pk:
            Order.objects.filter(pk=first.pk).update(status=Status.READY)
        return real_move(order_id, new_status, user)

    monkeypatch.setattr(services, "move_order", chef_was_faster)
    assert mark_due_orders_ready() == 1
    second.refresh_from_db()
    assert second.status == Status.READY


@pytest.mark.django_db
def test_timer_is_logged_and_emails_the_customer(alice, caplog, django_capture_on_commit_callbacks):
    caplog.set_level("INFO")
    order = make_order(alice, 1, due_in=-1)

    with django_capture_on_commit_callbacks(execute=True):
        tasks.check_ready_orders()

    events = {r.message: r.data for r in caplog.records if r.name == "bitetime.orders"}
    assert events["order_status_changed"]["username"] == "timer"
    assert events["order_status_changed"]["user_id"] is None
    assert events["order_email_sent"] == {"order_id": order.pk, "status": "READY"}
    assert [m.subject for m in mail.outbox] == [f"Your order #{order.pk} is ready"]


def test_every_minute_checks_now_and_30_seconds_later(monkeypatch):
    calls = []

    class FakeJob:
        def __call__(self):
            calls.append(0)

        def schedule(self, delay):
            calls.append(delay)

    monkeypatch.setattr(tasks, "check_ready_orders", FakeJob())
    tasks.check_ready_orders_every_30_seconds.call_local()
    assert calls == [0, 30]


# The emails


@pytest.mark.django_db
def test_customer_gets_an_email_at_in_prep_and_ready_only(
    alice, waiter, chef, pizza, django_capture_on_commit_callbacks
):
    order = make_order(alice, 7, status=Status.PLACED)
    OrderItem.objects.create(order=order, menu_item=pizza, quantity=1, unit_price_at_time=1)
    sent = {}
    steps = [("queue", waiter), ("start-prep", chef), ("mark-ready", chef), ("serve", waiter)]
    for step, user in steps:
        mail.outbox.clear()
        with django_capture_on_commit_callbacks(execute=True):
            response = client_for(user).patch(f"/api/v1/orders/{order.pk}/{step}/")
        assert response.status_code == 200
        sent[step] = list(mail.outbox)

    assert sent["queue"] == sent["serve"] == []
    [cooking], [ready] = sent["start-prep"], sent["mark-ready"]
    assert cooking.to == ready.to == ["alice@example.com"]
    assert "about 15 minutes" in cooking.body
    assert "table 7" in ready.body


@pytest.mark.django_db
def test_customer_without_an_email_address_is_skipped(alice):
    alice.email = ""
    alice.save()
    notifications.send_order_email(make_order(alice, 1, due_in=5).pk, "READY")
    assert mail.outbox == []


@pytest.mark.django_db
def test_order_still_moves_when_the_job_cannot_be_stored(
    alice, chef, monkeypatch, django_capture_on_commit_callbacks
):
    order = make_order(alice, 1, due_in=5)

    def broken(*args):
        raise ConnectionError("no job storage")

    monkeypatch.setattr("apps.orders.services.send_order_email", broken)
    with django_capture_on_commit_callbacks(execute=True):
        response = client_for(chef).patch(f"/api/v1/orders/{order.pk}/mark-ready/")
    assert response.status_code == 200
    order.refresh_from_db()
    assert order.status == Status.READY
