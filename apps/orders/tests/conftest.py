from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from apps.menu.models import MenuItem

User = get_user_model()


def make_user(username, role=User.Role.CUSTOMER):
    return User.objects.create_user(
        username=username, email=f"{username}@example.com", password="x", role=role
    )


def client_for(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def alice():
    return make_user("alice")


@pytest.fixture
def bob():
    return make_user("bob")


@pytest.fixture
def waiter():
    return make_user("waiter", User.Role.WAITER)


@pytest.fixture
def chef():
    return make_user("chef", User.Role.CHEF)


@pytest.fixture
def pizza():
    return MenuItem.objects.create(name="Pizza", price=Decimal("9.50"), estimated_prep_minutes=15)


@pytest.fixture
def soup():
    return MenuItem.objects.create(name="Soup", price=Decimal("4.25"), estimated_prep_minutes=3)
