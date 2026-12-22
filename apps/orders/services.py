"""
Order business rules. Views stay thin and call these functions.
"""

from typing import NamedTuple

from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from apps.menu.models import MenuItem
from apps.users.models import User

from .exceptions import InvalidTransition, ItemUnavailable, TableOccupied
from .models import Order, OrderItem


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

    items: list of {"menu_item": MenuItem, "quantity": int}, each dish once.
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
            unit_price_at_time=dishes[line["menu_item"].pk].price,
        )
        for line in items
    )
    return order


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

    order.status = new_status
    setattr(order, transition.timestamp_field, timezone.now())
    order.save(update_fields=["status", transition.timestamp_field, "updated_at"])
    return order
