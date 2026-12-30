"""Emails to the customer about their order. Sent by the worker, so the chef never waits."""

import logging
import math

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone
from huey.contrib.djhuey import db_task

from .models import Order

logger = logging.getLogger("bitetime.orders")

# The customer gets an email when the order reaches one of these.
NOTIFY_STATUSES = {Order.Status.IN_PREP, Order.Status.READY}


def order_email(order, status):
    """Subject and text of the email."""
    if status == Order.Status.READY:
        subject = f"Your order #{order.pk} is ready"
        text = f"Your food is ready. A waiter is bringing it to table {order.table_number}."
    else:
        subject = f"We are preparing your order #{order.pk}"
        seconds = (order.estimated_ready_at - timezone.now()).total_seconds()
        minutes = max(1, math.ceil(seconds / 60))
        unit = "minute" if minutes == 1 else "minutes"
        text = f"The chef started cooking. Your food should be ready in about {minutes} {unit}."
    return subject, f"Hi {order.customer.username},\n\n{text}\n\nBiteTime"


@db_task(retries=3, retry_delay=60)  # mail server down? Try again after a minute, 3 times.
def send_order_email(order_id, status):
    order = Order.objects.select_related("customer").get(pk=order_id)
    if not order.customer.email:
        return
    subject, text = order_email(order, status)
    send_mail(subject, text, settings.DEFAULT_FROM_EMAIL, [order.customer.email])
    # The address is personal data, so it is not logged.
    logger.info("order_email_sent", extra={"data": {"order_id": order_id, "status": status}})
