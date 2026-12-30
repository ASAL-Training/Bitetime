import json
import logging
import sys

import pytest
from django.contrib.auth import get_user_model
from django.http import HttpResponse
from django.test import RequestFactory
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from apps.core.log_format import JsonFormatter
from apps.core.middleware import RequestLogMiddleware

PASSWORD = "S3cure-pass-123"


def request_lines(caplog):
    return [r for r in caplog.records if r.name == "bitetime.requests"]


@pytest.fixture
def alice():
    return get_user_model().objects.create_user(
        username="alice", email="alice@example.com", password=PASSWORD
    )


@pytest.mark.django_db
def test_request_is_logged_with_the_user_of_the_token(caplog, alice):
    caplog.set_level(logging.INFO)
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Token {Token.objects.create(user=alice).key}")

    client.get("/api/v1/auth/me/")

    [line] = request_lines(caplog)
    assert line.levelname == "INFO"
    assert line.data.pop("duration_ms") >= 0
    assert line.data == {
        "method": "GET",
        "path": "/api/v1/auth/me/",
        "status": 200,
        "user_id": alice.pk,
        "username": "alice",
    }


@pytest.mark.django_db
def test_refused_request_without_login_is_a_warning(caplog):
    caplog.set_level(logging.INFO)
    APIClient().get("/api/v1/auth/me/")

    [line] = request_lines(caplog)
    assert line.levelname == "WARNING"
    assert line.data["status"] == 401
    assert line.data["username"] is None


def test_browser_icon_requests_are_not_logged(caplog):
    caplog.set_level(logging.INFO)
    assert APIClient().get("/favicon.ico").status_code == 404
    assert request_lines(caplog) == []


def test_server_error_and_missing_user(caplog):
    # No login middleware ran, so the request has no user at all.
    middleware = RequestLogMiddleware(lambda request: HttpResponse(status=500))
    middleware(RequestFactory().get("/x/"))

    [line] = request_lines(caplog)
    assert line.levelname == "ERROR"
    assert line.data["user_id"] is None


@pytest.mark.django_db
def test_passwords_tokens_and_query_strings_are_never_logged(caplog, alice):
    caplog.set_level(logging.DEBUG)
    client = APIClient()
    body = {"username": "alice", "password": PASSWORD}
    token = client.post("/api/v1/auth/login/", body, format="json").json()["token"]
    client.credentials(HTTP_AUTHORIZATION=f"Token {token}")
    client.get("/api/v1/auth/me/?secret=in-the-url")

    lines = request_lines(caplog)
    assert len(lines) == 2
    output = "\n".join(JsonFormatter().format(line) for line in lines)
    for secret in (PASSWORD, token, "in-the-url"):
        assert secret not in output


def test_json_formatter_writes_one_line_even_with_a_traceback():
    try:
        raise ValueError("line one\nline two")
    except ValueError:
        record = logging.LogRecord("x", logging.ERROR, "", 0, "Bad %s", ("thing",), sys.exc_info())
    record.data = {"order_id": 5}

    output = JsonFormatter().format(record)

    assert "\n" not in output
    entry = json.loads(output)
    assert entry["message"] == "Bad thing"
    assert entry["level"] == "ERROR"
    assert entry["order_id"] == 5
    assert "ValueError" in entry["exception"]
