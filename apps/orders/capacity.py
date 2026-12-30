"""How busy the kitchen is right now. Used by `manage.py calculate_kitchen_capacity`."""

from dataclasses import dataclass
from datetime import timedelta

from django.db.models import F, Sum
from django.utils import timezone

from apps.menu.models import Station

from .models import Order, OrderItem
from .services import kitchen_backlog

KITCHEN_STATUSES = [Order.Status.QUEUED, Order.Status.IN_PREP]


@dataclass
class StationLoad:
    name: str
    minutes: int  # prep minutes of all its dishes: 2 pizzas of 15 minutes = 30
    overloaded: bool


@dataclass
class KitchenCapacity:
    queued: int
    in_prep: int
    late: int  # still cooking although the estimated time has passed
    backlog: timedelta
    average_delay: timedelta
    stations: list[StationLoad]  # busiest first

    @property
    def bottleneck(self):
        return self.stations[0] if self.stations else None


def average_prep_delay(orders, now):
    """
    How long orders wait in the queue before the chef starts, on average.
    An order that is still waiting counts with its waiting time so far.
    """
    waits = [
        (order.prep_started_at or now) - order.queued_at for order in orders if order.queued_at
    ]
    return sum(waits, timedelta(0)) / len(waits) if waits else timedelta(0)


def station_loads(limit_minutes):
    rows = (
        OrderItem.objects.filter(order__status__in=KITCHEN_STATUSES)
        .values("menu_item__station")
        .annotate(minutes=Sum(F("quantity") * F("menu_item__estimated_prep_minutes")))
        .order_by("-minutes", "menu_item__station")
    )
    return [
        StationLoad(
            name=Station(row["menu_item__station"]).label,
            minutes=row["minutes"],
            overloaded=row["minutes"] > limit_minutes,
        )
        for row in rows
    ]


def kitchen_capacity(limit_minutes):
    """Look at the QUEUED and IN_PREP orders. A station above limit_minutes is overloaded."""
    now = timezone.now()
    orders = list(Order.objects.filter(status__in=KITCHEN_STATUSES))
    cooking = [order for order in orders if order.status == Order.Status.IN_PREP]
    return KitchenCapacity(
        queued=len(orders) - len(cooking),
        in_prep=len(cooking),
        late=sum(1 for o in cooking if o.estimated_ready_at and o.estimated_ready_at < now),
        backlog=kitchen_backlog(now),
        average_delay=average_prep_delay(orders, now),
        stations=station_loads(limit_minutes),
    )
