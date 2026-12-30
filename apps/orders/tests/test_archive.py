import logging

import pytest

from apps.orders import tasks
from apps.orders.models import Order

from .conftest import client_for

URL = "/api/v1/orders/"


@pytest.mark.django_db
def test_midnight_job_archives_served_orders_once(alice, caplog):
    caplog.set_level(logging.INFO)
    served = Order.objects.create(customer=alice, table_number=1, status="SERVED")
    active = [
        Order.objects.create(customer=alice, table_number=table, status=status)
        for table, status in enumerate(Order.ACTIVE_STATUSES, start=1)
    ]

    tasks.archive_orders_at_midnight.call_local()

    served.refresh_from_db()
    first_time = served.archived_at
    assert first_time is not None
    assert not Order.objects.filter(pk__in=[o.pk for o in active], archived_at__isnull=False)

    tasks.archive_orders_at_midnight.call_local()  # the next night
    served.refresh_from_db()
    assert served.archived_at == first_time
    assert [r.data for r in caplog.records if r.message == "orders_archived"] == [
        {"count": 1},
        {"count": 0},
    ]


@pytest.mark.django_db
def test_customer_sees_archived_orders_only_when_asking(alice, bob):
    old = Order.objects.create(customer=alice, table_number=1, status="SERVED")
    tasks.archive_orders_at_midnight.call_local()
    new = Order.objects.create(customer=alice, table_number=1)

    def ids(client, query=""):
        return [order["id"] for order in client.get(URL + query).json()["results"]]

    client = client_for(alice)
    assert ids(client) == ids(client, "?archived=false") == [new.pk]
    assert ids(client, "?archived=true") == [old.pk]
    assert client.get(f"{URL}{old.pk}/").status_code == 200  # still there
    assert ids(client_for(bob), "?archived=true") == []
    assert client.get(URL + "?archived=maybe").status_code == 400
