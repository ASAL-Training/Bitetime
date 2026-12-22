from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from rest_framework import serializers
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.test import APIClient, APIRequestFactory
from rest_framework.views import APIView

from apps.core.exceptions import DomainError

factory = APIRequestFactory()


def make_view(error, permission=AllowAny):
    """A throwaway API view that raises `error`, to check how errors are rendered."""

    class RaisingView(APIView):
        permission_classes = [permission]

        def get(self, request):
            raise error

    return RaisingView.as_view()


def call(view):
    response = view(factory.get("/"))
    response.render()
    return response


def test_validation_error_keeps_field_details():
    response = call(make_view(serializers.ValidationError({"email": ["Required."]})))
    assert response.status_code == 400
    assert response.data == {
        "error": {
            "code": "validation_error",
            "message": "Invalid input.",
            "details": {"email": ["Required."]},
        }
    }


def test_django_validation_error_becomes_400():
    response = call(make_view(DjangoValidationError({"title": ["Too long."]})))
    assert response.status_code == 400
    assert response.data["error"]["details"] == {"title": ["Too long."]}


def test_not_found():
    response = call(make_view(Http404()))
    assert response.status_code == 404
    assert response.data["error"]["code"] == "not_found"
    assert response.data["error"]["details"] is None


def test_not_authenticated_keeps_auth_header():
    response = call(make_view(Exception("never reached"), permission=IsAuthenticated))
    assert response.status_code == 401
    assert response.data["error"]["code"] == "not_authenticated"
    assert response["WWW-Authenticate"] == "Token"


def test_unexpected_error_returns_json_500():
    # pytest-django runs with DEBUG=False, like production.
    response = call(make_view(ZeroDivisionError("bug")))
    assert response.status_code == 500
    assert response.data["error"] == {
        "code": "server_error",
        "message": "Something went wrong on our side.",
        "details": None,
    }


def test_unknown_url_returns_json_404():
    response = APIClient().get("/api/v1/does-not-exist/")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_domain_error_is_409_with_details():
    response = call(make_view(DomainError("Kitchen is closed.", details={"opens_at": "10:00"})))
    assert response.status_code == 409
    assert response.data["error"] == {
        "code": "conflict",
        "message": "Kitchen is closed.",
        "details": {"opens_at": "10:00"},
    }


def test_domain_error_without_arguments_uses_the_defaults():
    response = call(make_view(DomainError()))
    assert response.data["error"] == {
        "code": "conflict",
        "message": "This action is not possible right now.",
        "details": None,
    }
