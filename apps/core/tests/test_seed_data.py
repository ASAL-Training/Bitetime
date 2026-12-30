import pytest
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command

from apps.menu.models import MenuItem

User = get_user_model()


@pytest.fixture
def seed_settings(settings):
    settings.DEBUG = True
    settings.SEED_STAFF_PASSWORD = "Seed-pass-123"
    return settings


@pytest.mark.django_db
def test_seed_creates_menu_and_staff_and_can_run_twice(seed_settings):
    call_command("seed_data")
    call_command("seed_data")  # running again must not fail or duplicate anything

    assert MenuItem.objects.count() == 10
    assert MenuItem.objects.filter(is_available=True).count() == 10
    assert MenuItem.objects.get(name="Beef Burger").station == "grill"
    waiter = User.objects.get(username="waiter")
    chef = User.objects.get(username="chef")
    assert waiter.role == User.Role.WAITER
    assert chef.role == User.Role.CHEF
    assert chef.check_password("Seed-pass-123")


@pytest.mark.django_db
def test_seed_needs_a_staff_password(seed_settings):
    seed_settings.SEED_STAFF_PASSWORD = ""
    with pytest.raises(CommandError, match="SEED_STAFF_PASSWORD"):
        call_command("seed_data")
    assert not User.objects.exists()


@pytest.mark.django_db
def test_seed_refuses_to_run_in_production(seed_settings):
    seed_settings.DEBUG = False
    with pytest.raises(CommandError, match="development only"):
        call_command("seed_data")
    assert not MenuItem.objects.exists()
