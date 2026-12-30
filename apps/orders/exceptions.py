"""
Errors of the ordering rules (not input mistakes): the request is well-formed,
but it doesn't fit the current state of the restaurant. All of them give 409 Conflict.
"""

from apps.core.exceptions import DomainError


class TableOccupied(DomainError):
    default_code = "table_occupied"
    default_detail = "This table already has an active order."

    def __init__(self, table_number):
        super().__init__(details={"table_number": table_number})


class ItemUnavailable(DomainError):
    default_code = "item_unavailable"
    default_detail = "Some dishes in the order are not available right now."

    def __init__(self, dishes):
        dishes = sorted(dishes, key=lambda dish: dish.name)
        super().__init__(
            f"Not available right now: {', '.join(dish.name for dish in dishes)}.",
            details={"menu_items": [dish.pk for dish in dishes]},
        )


class InvalidTransition(DomainError):
    """An order can only move one step forward: PLACED > QUEUED > IN_PREP > READY > SERVED."""

    default_code = "invalid_transition"
    default_detail = "The order cannot move to this status."

    def __init__(self, current, requested):
        super().__init__(
            f"An order that is {current} cannot become {requested}.",
            details={"current_status": str(current), "requested_status": str(requested)},
        )
