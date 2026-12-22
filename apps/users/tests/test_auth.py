import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from apps.users.models import Profile

User = get_user_model()
PASSWORD = "S3cure-pass-123"


@pytest.fixture
def api():
    return APIClient()


@pytest.mark.django_db
def test_register_login_and_me(api):
    response = api.post(
        "/api/v1/auth/register/",
        {"username": "alice", "email": "alice@example.com", "password": PASSWORD},
        format="json",
    )
    assert response.status_code == 201
    assert User.objects.get(username="alice").check_password(PASSWORD)

    response = api.post(
        "/api/v1/auth/login/", {"username": "alice", "password": PASSWORD}, format="json"
    )
    assert response.status_code == 200
    token = response.json()["token"]

    api.credentials(HTTP_AUTHORIZATION=f"Token {token}")
    response = api.get("/api/v1/auth/me/")
    assert response.status_code == 200
    assert response.json()["username"] == "alice"


@pytest.mark.django_db
def test_me_requires_token(api):
    assert api.get("/api/v1/auth/me/").status_code == 401


@pytest.mark.django_db
def test_email_must_be_unique(api):
    User.objects.create_user(username="alice", email="alice@example.com", password=PASSWORD)
    response = api.post(
        "/api/v1/auth/register/",
        {"username": "bob", "email": "alice@example.com", "password": PASSWORD},
        format="json",
    )
    assert response.status_code == 400
    assert "email" in response.json()["error"]["details"]


def login(api, username="alice", password=PASSWORD):
    response = api.post(
        "/api/v1/auth/login/", {"username": username, "password": password}, format="json"
    )
    return response


@pytest.fixture
def alice():
    return User.objects.create_user(username="alice", email="alice@example.com", password=PASSWORD)


@pytest.mark.django_db
def test_wrong_password_gives_validation_error(api, alice):
    response = login(api, password="wrong")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_error"


@pytest.mark.django_db
def test_logout_deletes_token(api, alice):
    token = login(api).json()["token"]
    api.credentials(HTTP_AUTHORIZATION=f"Token {token}")

    assert api.post("/api/v1/auth/logout/").status_code == 204
    assert api.get("/api/v1/auth/me/").status_code == 401


@pytest.mark.django_db
def test_change_password_rotates_token(api, alice):
    old_token = login(api).json()["token"]
    api.credentials(HTTP_AUTHORIZATION=f"Token {old_token}")
    new_password = "N3w-secure-pass-456"

    response = api.post(
        "/api/v1/auth/change-password/",
        {"old_password": PASSWORD, "new_password": new_password},
        format="json",
    )
    assert response.status_code == 200
    new_token = response.json()["token"]
    assert new_token != old_token

    api.credentials(HTTP_AUTHORIZATION=f"Token {old_token}")
    assert api.get("/api/v1/auth/me/").status_code == 401
    alice.refresh_from_db()
    assert alice.check_password(new_password)


@pytest.mark.django_db
def test_change_password_checks_old_and_new(api, alice):
    api.force_authenticate(alice)
    response = api.post(
        "/api/v1/auth/change-password/",
        {"old_password": "wrong", "new_password": "123"},
        format="json",
    )
    assert response.status_code == 400
    assert set(response.json()["error"]["details"]) == {"old_password", "new_password"}


@pytest.mark.django_db
def test_profile_is_created_and_updated(api, alice):
    api.force_authenticate(alice)

    response = api.get("/api/v1/auth/profile/")
    assert response.status_code == 200
    assert response.json()["username"] == "alice"
    assert response.json()["bio"] == ""

    response = api.patch("/api/v1/auth/profile/", {"bio": "Hi!"}, format="json")
    assert response.status_code == 200
    assert Profile.objects.get(user=alice).bio == "Hi!"


@pytest.mark.django_db
def test_profile_avatar_url_is_read_only_and_put_not_allowed(api, alice):
    api.force_authenticate(alice)

    response = api.patch(
        "/api/v1/auth/profile/", {"avatar_url": "https://evil.com/x.png"}, format="json"
    )
    assert response.status_code == 200
    assert response.json()["avatar_url"] is None

    assert api.put("/api/v1/auth/profile/", {}, format="json").status_code == 405
