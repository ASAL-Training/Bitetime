import pytest
from django.contrib.auth import get_user_model
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from apps.users.models import Profile

User = get_user_model()
URL = "/api/v1/auth/profile/avatar/"


@pytest.fixture(autouse=True)
def memory_storage(settings):
    """Keep test uploads in memory instead of writing to media/ (or S3)."""
    settings.STORAGES = {
        **settings.STORAGES,
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    }


@pytest.fixture
def api():
    user = User.objects.create_user(
        username="chef", email="chef@example.com", password="x", role=User.Role.CHEF
    )
    client = APIClient()
    client.force_authenticate(user)
    client.user = user
    return client


def image(name="me.PNG", content_type="image/png", size=100):
    return SimpleUploadedFile(name, b"x" * size, content_type=content_type)


@pytest.mark.django_db
def test_upload_replace_and_delete_avatar(api):
    response = api.put(URL, {"avatar": image()}, format="multipart")
    assert response.status_code == 200
    first_key = Profile.objects.get(user=api.user).avatar
    assert first_key.startswith("avatars/") and first_key.endswith(".png")
    assert default_storage.exists(first_key)
    assert response.json()["avatar_url"].startswith("http://testserver/media/avatars/")

    # Uploading again replaces the file and deletes the old one.
    api.put(URL, {"avatar": image()}, format="multipart")
    second_key = Profile.objects.get(user=api.user).avatar
    assert second_key != first_key
    assert not default_storage.exists(first_key)

    assert api.delete(URL).status_code == 204
    assert Profile.objects.get(user=api.user).avatar == ""
    assert not default_storage.exists(second_key)


@pytest.mark.django_db
@pytest.mark.parametrize(
    "upload",
    [
        image(name="notes.txt", content_type="text/plain"),
        image(size=3 * 1024 * 1024),
    ],
    ids=["wrong-type", "too-large"],
)
def test_bad_avatar_is_rejected(api, upload):
    response = api.put(URL, {"avatar": upload}, format="multipart")
    assert response.status_code == 400
    assert "avatar" in response.json()["error"]["details"]
    assert not Profile.objects.filter(user=api.user).exclude(avatar="").exists()


@pytest.mark.django_db
@pytest.mark.parametrize("role", [User.Role.CUSTOMER, User.Role.WAITER])
def test_only_chefs_can_upload_an_avatar(role):
    user = User.objects.create_user(username="u", email="u@example.com", password="x", role=role)
    client = APIClient()
    client.force_authenticate(user)

    response = client.put(URL, {"avatar": image()}, format="multipart")
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "permission_denied"
    assert client.delete(URL).status_code == 403
