from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from apps.menu.models import MenuItem

User = get_user_model()
LIST_URL = "/api/v1/menu/"


@pytest.fixture(autouse=True)
def memory_storage(settings):
    """Keep test uploads in memory instead of writing to media/ (or S3)."""
    settings.STORAGES = {
        **settings.STORAGES,
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    }


@pytest.fixture
def api():
    return APIClient()


def dish(name, allergens=(), available=True, price="5.00", minutes=10):
    return MenuItem.objects.create(
        name=name,
        price=Decimal(price),
        estimated_prep_minutes=minutes,
        allergens=list(allergens),
        is_available=available,
    )


def names(response):
    assert response.status_code == 200, response.json()
    return [item["name"] for item in response.json()["results"]]


def image(name="dish.jpg", content_type="image/jpeg", size=100):
    return SimpleUploadedFile(name, b"x" * size, content_type=content_type)


def user_with(role):
    return User.objects.create_user(
        username=role.lower(), email=f"{role.lower()}@example.com", password="x", role=role
    )


# Reading the menu


@pytest.mark.django_db
def test_anyone_can_read_the_menu_sorted_by_name(api):
    dish("Soup")
    dish("Pizza", allergens=["gluten", "dairy"], price="9.50", minutes=15)

    response = api.get(LIST_URL)

    assert names(response) == ["Pizza", "Soup"]
    pizza = response.json()["results"][0]
    assert pizza == {
        "id": pizza["id"],
        "name": "Pizza",
        "description": "",
        "price": "9.50",
        "estimated_prep_minutes": 15,
        "is_available": True,
        "allergens": ["gluten", "dairy"],
        "thumbnail_url": None,
    }


@pytest.mark.django_db
def test_menu_detail(api):
    soup = dish("Soup")
    response = api.get(f"{LIST_URL}{soup.id}/")
    assert response.status_code == 200
    assert response.json()["name"] == "Soup"

    response = api.get(f"{LIST_URL}9999/")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


@pytest.mark.django_db
def test_filter_by_availability(api):
    dish("Soup")
    dish("Pizza", available=False)

    assert names(api.get(LIST_URL, {"is_available": "true"})) == ["Soup"]
    assert names(api.get(LIST_URL, {"is_available": "false"})) == ["Pizza"]

    response = api.get(LIST_URL, {"is_available": "maybe"})
    assert response.status_code == 400
    assert "is_available" in response.json()["error"]["details"]


@pytest.mark.django_db
def test_exclude_allergens(api):
    dish("Soup")
    dish("Pizza", allergens=["gluten", "dairy"])
    dish("Brownie", allergens=["nuts", "gluten"])
    dish("Salad", allergens=["dairy"])

    assert names(api.get(LIST_URL, {"exclude_allergens": "gluten"})) == ["Salad", "Soup"]
    assert names(api.get(LIST_URL, {"exclude_allergens": "gluten, DAIRY"})) == ["Soup"]
    assert names(api.get(LIST_URL, {"exclude_allergens": "fish"})) == [
        "Brownie",
        "Pizza",
        "Salad",
        "Soup",
    ]


@pytest.mark.django_db
def test_unknown_allergen_is_a_validation_error(api):
    response = api.get(LIST_URL, {"exclude_allergens": "gluten,chocolate"})
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert error["details"]["exclude_allergens"] == ["Unknown allergen(s): chocolate."]


@pytest.mark.django_db
def test_menu_is_read_only_through_the_api(api):
    api.force_authenticate(user_with(User.Role.CHEF))
    response = api.post(LIST_URL, {"name": "X"}, format="json")
    assert response.status_code == 405


# Thumbnail upload


@pytest.mark.django_db
@pytest.mark.parametrize("role", [User.Role.WAITER, User.Role.CHEF])
def test_staff_can_upload_replace_and_delete_a_thumbnail(api, role):
    soup = dish("Soup")
    url = f"{LIST_URL}{soup.id}/thumbnail/"
    api.force_authenticate(user_with(role))

    response = api.put(url, {"thumbnail": image()}, format="multipart")
    assert response.status_code == 200
    soup.refresh_from_db()
    first_key = soup.thumbnail
    assert first_key.startswith("menu-thumbnails/") and first_key.endswith(".jpg")
    assert default_storage.exists(first_key)
    assert response.json()["thumbnail_url"].startswith("http://testserver/media/menu-thumbnails/")

    # Uploading again replaces the file and deletes the old one.
    api.put(url, {"thumbnail": image()}, format="multipart")
    soup.refresh_from_db()
    assert soup.thumbnail != first_key
    assert not default_storage.exists(first_key)

    second_key = soup.thumbnail
    assert api.delete(url).status_code == 204
    soup.refresh_from_db()
    assert soup.thumbnail == ""
    assert not default_storage.exists(second_key)


@pytest.mark.django_db
def test_customers_and_visitors_cannot_upload_a_thumbnail(api):
    soup = dish("Soup")
    url = f"{LIST_URL}{soup.id}/thumbnail/"

    assert api.put(url, {"thumbnail": image()}, format="multipart").status_code == 401

    api.force_authenticate(user_with(User.Role.CUSTOMER))
    assert api.put(url, {"thumbnail": image()}, format="multipart").status_code == 403
    assert api.delete(url).status_code == 403


@pytest.mark.django_db
@pytest.mark.parametrize(
    "upload",
    [image(name="menu.pdf", content_type="application/pdf"), image(size=3 * 1024 * 1024)],
    ids=["wrong-type", "too-large"],
)
def test_bad_thumbnail_is_rejected(api, upload):
    soup = dish("Soup")
    api.force_authenticate(user_with(User.Role.CHEF))

    response = api.put(f"{LIST_URL}{soup.id}/thumbnail/", {"thumbnail": upload}, format="multipart")

    assert response.status_code == 400
    assert "thumbnail" in response.json()["error"]["details"]
    soup.refresh_from_db()
    assert soup.thumbnail == ""


@pytest.mark.django_db
def test_thumbnail_for_missing_dish_is_404(api):
    api.force_authenticate(user_with(User.Role.CHEF))
    response = api.put(f"{LIST_URL}9999/thumbnail/", {"thumbnail": image()}, format="multipart")
    assert response.status_code == 404
