from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from rest_framework.authtoken.models import Token
from rest_framework.response import Response
from rest_framework.test import APIClient, APIRequestFactory, force_authenticate
from rest_framework.views import APIView

from apps.users.permissions import IsChef, IsCustomer, IsStaff, IsWaiter

User = get_user_model()
PASSWORD = "S3cure-pass-123"
Role = User.Role


@pytest.fixture
def api():
    return APIClient()


def make_user(role, username=None):
    username = username or role.lower()
    return User.objects.create_user(
        username=username, email=f"{username}@example.com", password=PASSWORD, role=role
    )


def login(api, username):
    response = api.post(
        "/api/v1/auth/login/", {"username": username, "password": PASSWORD}, format="json"
    )
    assert response.status_code == 200
    return response.json()["token"]


# Roles


@pytest.mark.django_db
def test_new_users_are_customers_by_default():
    user = User.objects.create_user(username="a", email="a@example.com", password=PASSWORD)
    assert user.role == Role.CUSTOMER
    assert user.is_customer and not user.is_waiter and not user.is_chef


@pytest.mark.django_db
def test_register_always_creates_a_customer(api):
    response = api.post(
        "/api/v1/auth/register/",
        {"username": "sneaky", "email": "s@example.com", "password": PASSWORD, "role": "CHEF"},
        format="json",
    )
    assert response.status_code == 201
    assert response.json()["role"] == "CUSTOMER"
    assert User.objects.get(username="sneaky").role == Role.CUSTOMER


@pytest.mark.django_db
def test_me_shows_the_role_and_it_cannot_be_changed_there(api):
    chef = make_user(Role.CHEF)
    api.force_authenticate(chef)
    assert api.get("/api/v1/auth/me/").json()["role"] == "CHEF"
    # /me/ is read-only
    assert api.patch("/api/v1/auth/me/", {"role": "WAITER"}, format="json").status_code == 405


# Token expiry


@pytest.mark.django_db
def test_fresh_token_works(api):
    make_user(Role.CUSTOMER, "alice")
    api.credentials(HTTP_AUTHORIZATION=f"Token {login(api, 'alice')}")
    assert api.get("/api/v1/auth/me/").status_code == 200


@pytest.mark.django_db
def test_expired_token_is_rejected_and_deleted(api, settings):
    settings.TOKEN_TTL = timedelta(hours=24)
    alice = make_user(Role.CUSTOMER, "alice")
    token = Token.objects.create(user=alice)
    Token.objects.filter(pk=token.pk).update(created=token.created - timedelta(hours=25))

    api.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
    response = api.get("/api/v1/auth/me/")

    assert response.status_code == 401
    assert response.json()["error"]["message"] == "Token has expired. Log in again."
    assert not Token.objects.filter(user=alice).exists()


@pytest.mark.django_db
def test_login_replaces_an_expired_token(api):
    alice = make_user(Role.CUSTOMER, "alice")
    old = Token.objects.create(user=alice)
    Token.objects.filter(pk=old.pk).update(created=old.created - timedelta(days=2))

    new_key = login(api, "alice")

    assert new_key != old.key
    api.credentials(HTTP_AUTHORIZATION=f"Token {new_key}")
    assert api.get("/api/v1/auth/me/").status_code == 200


@pytest.mark.django_db
def test_login_reuses_a_token_that_has_not_expired(api):
    make_user(Role.CUSTOMER, "alice")
    assert login(api, "alice") == login(api, "alice")


# Permission classes


def call_view(permission, user=None):
    """Run a tiny view protected by `permission` and return the status code."""

    class View(APIView):
        permission_classes = [permission]

        def get(self, request):
            return Response({"ok": True})

    request = APIRequestFactory().get("/")
    if user:
        force_authenticate(request, user=user)
    return View.as_view()(request).status_code


ALLOWED = {
    IsCustomer: {Role.CUSTOMER},
    IsWaiter: {Role.WAITER},
    IsChef: {Role.CHEF},
    IsStaff: {Role.WAITER, Role.CHEF},
}


@pytest.mark.django_db
@pytest.mark.parametrize("permission", ALLOWED, ids=lambda p: p.__name__)
@pytest.mark.parametrize("role", Role.values)
def test_permission_classes_by_role(permission, role):
    user = make_user(role)
    expected = 200 if role in ALLOWED[permission] else 403
    assert call_view(permission, user) == expected


@pytest.mark.django_db
@pytest.mark.parametrize("permission", ALLOWED, ids=lambda p: p.__name__)
def test_permission_classes_need_a_logged_in_user(permission):
    assert call_view(permission) in (401, 403)
