"""
Order business rules. Views stay thin and call these functions.
"""

import logging
from datetime import timedelta
from typing import NamedTuple

from django.db import IntegrityError, transaction
from django.db.models import Max
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from apps.menu.models import MenuItem
from apps.users.models import User

from .exceptions import InvalidTransition, ItemUnavailable, TableOccupied
from .models import Order, OrderItem

logger = logging.getLogger("bitetime.orders")


def log_event(event, order, user, **data):
    """Log after the transaction is saved, so an order that was rolled back is never logged."""
    data = {"order_id": order.pk, "user_id": user.pk, "username": user.get_username(), **data}
    transaction.on_commit(lambda: logger.info(event, extra={"data": data}))


class Transition(NamedTuple):
    from_status: str  # the order must be in this status
    role: str  # only this role may do it
    timestamp_field: str  # filled in with the current time


# The whole status flow in one place: new status -> what is needed to get there.
# Every status has exactly one way in, so skipping a step or going back is impossible.
TRANSITIONS = {
    Order.Status.QUEUED: Transition(Order.Status.PLACED, User.Role.WAITER, "queued_at"),
    Order.Status.IN_PREP: Transition(Order.Status.QUEUED, User.Role.CHEF, "prep_started_at"),
    Order.Status.READY: Transition(Order.Status.IN_PREP, User.Role.CHEF, "ready_at"),
    Order.Status.SERVED: Transition(Order.Status.READY, User.Role.WAITER, "served_at"),
}


def table_is_free(table_number):
    return not Order.objects.filter(
        table_number=table_number, status__in=Order.ACTIVE_STATUSES
    ).exists()


@transaction.atomic
def place_order(*, customer, table_number, items, notes=""):
    """
    Create an order with its dishes, all or nothing.

    items: list of {"menu_item": MenuItem, "quantity": int}, each dish once,
    with an optional "special_instructions" text.
    Raises TableOccupied or ItemUnavailable; then nothing is saved.
    """
    # Lock the dishes until we finish, so a dish can't be switched off halfway,
    # and read each price once for the snapshot.
    ids = [line["menu_item"].pk for line in items]
    dishes = MenuItem.objects.select_for_update().in_bulk(ids)

    unavailable = [dish for dish in dishes.values() if not dish.is_available]
    if unavailable:
        raise ItemUnavailable(unavailable)

    if not table_is_free(table_number):
        raise TableOccupied(table_number)

    try:
        # Savepoint: if the database constraint fires (two orders at the same moment),
        # only this part is undone and we can answer with a clean error.
        with transaction.atomic():
            order = Order.objects.create(customer=customer, table_number=table_number, notes=notes)
    except IntegrityError as exc:
        raise TableOccupied(table_number) from exc

    OrderItem.objects.bulk_create(
        OrderItem(
            order=order,
            menu_item=dishes[line["menu_item"].pk],
            quantity=line["quantity"],
            special_instructions=line.get("special_instructions", ""),
            unit_price_at_time=dishes[line["menu_item"].pk].price,
        )
        for line in items
    )
    log_event("order_placed", order, customer, table_number=table_number, dishes=len(items))
    return order


def kitchen_backlog(now):
    """
    Time until the kitchen finishes the orders it is cooking now (IN_PREP).

    Each estimate already includes the orders started before it, so the latest one
    covers them all; adding them up would count the same minutes twice.
    QUEUED orders are not counted: they start later, so they don't delay this one.
    """
    latest = Order.objects.filter(status=Order.Status.IN_PREP).aggregate(
        latest=Max("estimated_ready_at")
    )["latest"]
    if latest is None or latest < now:  # nothing cooking, or it is already late
        return timedelta(0)
    return latest - now


def estimate_ready_at(order, now):
    """now + the longest prep time among the dishes + the kitchen backlog."""
    longest = order.lines.aggregate(longest=Max("menu_item__estimated_prep_minutes"))["longest"]
    return now + timedelta(minutes=longest or 0) + kitchen_backlog(now)


@transaction.atomic
def change_status(*, order_id, new_status, user):
    """
    Move an order one step forward.

    Raises PermissionDenied (wrong role), Http404 (no such order) or
    InvalidTransition (the order is not in the status right before new_status).
    """
    transition = TRANSITIONS[new_status]
    if user.role != transition.role:
        raise PermissionDenied(f"Only a {User.Role(transition.role).label.lower()} can do this.")

    # Lock the order: if two people press the button at the same moment,
    # the second one waits, then sees the new status and gets InvalidTransition.
    order = get_object_or_404(Order.objects.select_for_update(), pk=order_id)
    if order.status != transition.from_status:
        raise InvalidTransition(order.status, new_status)

    now = timezone.now()
    changed = ["status", transition.timestamp_field, "updated_at"]
    if new_status == Order.Status.IN_PREP:
        # Before the status changes, so the order isn't counted in its own backlog.
        order.estimated_ready_at = estimate_ready_at(order, now)
        changed.append("estimated_ready_at")

    order.status = new_status
    setattr(order, transition.timestamp_field, now)
    order.save(update_fields=changed)
    log_event(
        "order_status_changed",
        order,
        user,
        from_status=str(transition.from_status),
        to_status=str(new_status),
    )
    return order
