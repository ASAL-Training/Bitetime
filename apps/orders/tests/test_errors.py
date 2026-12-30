import pytest

from apps.core.exceptions import custom_exception_handler
from apps.orders import services
from apps.orders.exceptions import InvalidTransition, TableOccupied
from apps.orders.models import Order


def test_invalid_transition_error():
    exc = InvalidTransition(Order.Status.PLACED, Order.Status.SERVED)
    response = custom_exception_handler(exc, {})

    assert response.status_code == 409
    assert response.data["error"] == {
        "code": "invalid_transition",
        "message": "An order that is PLACED cannot become SERVED.",
        "details": {"current_status": "PLACED", "requested_status": "SERVED"},
    }


@pytest.mark.django_db
def test_two_orders_at_the_same_moment_give_a_clean_error(alice, bob, pizza, monkeypatch):
    """Both customers pass the "is the table free?" check; the database stops the second one."""
    items = [{"menu_item": pizza, "quantity": 1}]
    services.place_order(customer=alice, table_number=4, items=items)
    monkeypatch.setattr(services, "table_is_free", lambda table_number: True)

    with pytest.raises(TableOccupied):
        services.place_order(customer=bob, table_number=4, items=items)

    assert Order.objects.count() == 1
