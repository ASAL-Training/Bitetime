"""
Jobs that run on a timer. Huey finds this file by its name and runs the jobs in the worker:

    python manage.py run_huey
"""

import logging

from huey import crontab
from huey.contrib.djhuey import db_periodic_task, db_task, periodic_task

from .services import archive_served_orders, mark_due_orders_ready

logger = logging.getLogger("bitetime.orders")


@db_task()
def check_ready_orders():
    mark_due_orders_ready()


@periodic_task(crontab(minute="*"))
def check_ready_orders_every_30_seconds():
    """Huey's timer can't go below one minute, so every minute we check now and 30 seconds later."""
    check_ready_orders()
    check_ready_orders.schedule(delay=30)


@db_periodic_task(crontab(hour="0", minute="0"))  # midnight UTC
def archive_orders_at_midnight():
    logger.info("orders_archived", extra={"data": {"count": archive_served_orders()}})
