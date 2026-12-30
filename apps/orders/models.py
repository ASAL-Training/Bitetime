from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q

from apps.core.models import TimeStampedModel
from apps.menu.models import MenuItem


class Order(TimeStampedModel):
    class Status(models.TextChoices):
        PLACED = "PLACED", "Placed"
        QUEUED = "QUEUED", "Queued"
        IN_PREP = "IN_PREP", "In preparation"
        READY = "READY", "Ready"
        SERVED = "SERVED", "Served"

    # Every status except SERVED: the table is still in use.
    ACTIVE_STATUSES = [Status.PLACED, Status.QUEUED, Status.IN_PREP, Status.READY]

    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="orders"
    )
    table_number = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PLACED)
    notes = models.CharField(max_length=255, blank=True)
    # When each step happened. Empty until the order gets there.
    queued_at = models.DateTimeField(null=True, blank=True)
    prep_started_at = models.DateTimeField(null=True, blank=True)
    ready_at = models.DateTimeField(null=True, blank=True)
    served_at = models.DateTimeField(null=True, blank=True)
    # Calculated when the chef starts cooking, see estimate_ready_at() in services.py.
    estimated_ready_at = models.DateTimeField(null=True, blank=True)
    # Set by the midnight job once the order is served. Archived orders are kept,
    # but they are left out of the customer's normal list.
    archived_at = models.DateTimeField(null=True, blank=True)
    # The dishes in the order. The extra data per dish (quantity, price) lives in OrderItem.
    items = models.ManyToManyField(MenuItem, through="OrderItem", related_name="orders")

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            # The database itself refuses a second active order on the same table,
            # even if two customers press "order" at the same moment.
            models.UniqueConstraint(
                fields=["table_number"],
                condition=~Q(status="SERVED"),
                name="one_active_order_per_table",
            ),
        ]

    def __str__(self):
        return f"Order #{self.pk} (table {self.table_number}, {self.status})"

    @property
    def total(self) -> Decimal:
        return sum((line.line_total for line in self.lines.all()), Decimal("0.00"))


class OrderItem(models.Model):
    """One dish in an order: which dish, how many, and its price when the order was placed."""

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="lines")
    menu_item = models.ForeignKey(MenuItem, on_delete=models.PROTECT, related_name="order_lines")
    quantity = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    # Copied from the menu when ordering, so later price changes don't change old orders.
    unit_price_at_time = models.DecimalField(max_digits=8, decimal_places=2)
    # What the customer asks for on this dish, e.g. "no onions".
    special_instructions = models.CharField(max_length=255, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["order", "menu_item"], name="one_line_per_dish"),
        ]

    def __str__(self):
        return f"{self.quantity} x {self.menu_item}"

    @property
    def line_total(self) -> Decimal:
        return self.unit_price_at_time * self.quantity
