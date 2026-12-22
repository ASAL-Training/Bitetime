"""
Order business rules. Views stay thin and call these functions.
"""

from django.db import IntegrityError, transaction

from apps.menu.models import MenuItem

from .exceptions import ItemUnavailable, TableOccupied
from .models import Order, OrderItem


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

    unavailable = sorted(dishes[pk].name for pk in ids if not dishes[pk].is_available)
    if unavailable:
        raise ItemUnavailable(f"Not available right now: {', '.join(unavailable)}.")

    if not table_is_free(table_number):
        raise TableOccupied()

    try:
        # Savepoint: if the database constraint fires (two orders at the same moment),
        # only this part is undone and we can answer with a clean error.
        with transaction.atomic():
            order = Order.objects.create(customer=customer, table_number=table_number, notes=notes)
    except IntegrityError as exc:
        raise TableOccupied() from exc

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
