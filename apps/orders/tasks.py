"""
Jobs that run on a timer. Huey finds this file by its name and runs the jobs in the worker:

    python manage.py run_huey
"""

from huey import crontab
from huey.contrib.djhuey import db_task, periodic_task

from .services import mark_due_orders_ready


@db_task()
def check_ready_orders():
    mark_due_orders_ready()


@periodic_task(crontab(minute="*"))
def check_ready_orders_every_30_seconds():
    """Huey's timer can't go below one minute, so every minute we check now and 30 seconds later."""
    check_ready_orders()
    check_ready_orders.schedule(delay=30)
