import logging
from datetime import timedelta
from urllib.parse import parse_qs, urlsplit

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework.test import APIClient

from apps.media import tasks
from apps.media.models import UploadLink

URL = "/api/v1/media/presigned-url/"
VIDEO = {"content_type": "video/mp4", "size": 1000}
MB = 1024 * 1024
User = get_user_model()


@pytest.fixture(autouse=True)
def bucket(settings):
    settings.UPLOAD_LINK_TTL = timedelta(minutes=15)
    settings.LARGE_FILES_S3 = {
        "bucket_name": "large-files",
        "access_key": "test-key",
        "secret_key": "test-secret",
        "region_name": "",
        "endpoint_url": "http://storage.test:9000",
        "addressing_style": "path",
    }


def client_for(role):
    user = User.objects.create_user(role, f"{role}@example.com", "x", role=role)
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.mark.django_db
@pytest.mark.parametrize("role", ["WAITER", "CHEF"])
def test_staff_get_a_signed_link(role):
    response = client_for(role).post(URL, VIDEO, format="json")

    assert response.status_code == 201, response.json()
    data = response.json()
    assert data["method"] == "PUT"
    assert data["headers"] == {"Content-Type": "video/mp4"}

    link = UploadLink.objects.get()
    assert link.created_by.role == role
    assert data["key"] == link.key
    assert link.key.startswith("videos/") and link.key.endswith(".mp4")
    assert parse_datetime(data["expires_at"]) == link.expires_at

    url = urlsplit(data["url"])
    assert f"{url.scheme}://{url.netloc}{url.path}" == (
        f"http://storage.test:9000/large-files/{link.key}"
    )
    query = parse_qs(url.query)
    assert query["X-Amz-Expires"] == ["900"]
    # Type and size are signed, so the storage refuses a different file.
    assert query["X-Amz-SignedHeaders"] == ["content-length;content-type;host"]
    assert "test-secret" not in data["url"]


@pytest.mark.django_db
def test_customers_and_visitors_are_refused():
    assert client_for("CUSTOMER").post(URL, VIDEO, format="json").status_code == 403
    assert APIClient().post(URL, VIDEO, format="json").status_code == 401
    assert not UploadLink.objects.exists()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "body, field",
    [
        ({"content_type": "image/png", "size": 10}, "content_type"),
        ({"content_type": "video/mp4", "size": 500 * MB + 1}, "size"),
        ({"content_type": "application/pdf", "size": 50 * MB + 1}, "size"),
        ({"content_type": "application/pdf", "size": 0}, "size"),
        ({"content_type": "application/pdf"}, "size"),
    ],
)
def test_wrong_type_or_size_is_refused(body, field):
    response = client_for("CHEF").post(URL, body, format="json")
    assert response.status_code == 400
    assert list(response.json()["error"]["details"]) == [field]
    assert not UploadLink.objects.exists()


@pytest.mark.django_db
def test_largest_allowed_pdf():
    body = {"content_type": "application/pdf", "size": 50 * MB}
    response = client_for("CHEF").post(URL, body, format="json")
    assert response.status_code == 201
    assert response.json()["key"].startswith("documents/")


@pytest.mark.django_db
def test_clear_error_when_the_bucket_is_not_set_up(settings):
    settings.LARGE_FILES_S3 = {**settings.LARGE_FILES_S3, "bucket_name": ""}
    response = client_for("CHEF").post(URL, VIDEO, format="json")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "storage_not_configured"
    assert not UploadLink.objects.exists()


@pytest.mark.django_db
def test_link_is_never_logged(caplog, django_capture_on_commit_callbacks):
    caplog.set_level(logging.DEBUG, logger="bitetime")
    with django_capture_on_commit_callbacks(execute=True):
        client_for("CHEF").post(URL, VIDEO, format="json")
    [line] = [r for r in caplog.records if r.message == "upload_link_created"]
    assert line.data["key"] == UploadLink.objects.get().key
    logged = " ".join(f"{r.getMessage()} {getattr(r, 'data', '')}" for r in caplog.records)
    assert "X-Amz" not in logged


@pytest.mark.django_db
def test_midnight_job_deletes_only_expired_links():
    client = client_for("CHEF")
    keys = [client.post(URL, VIDEO, format="json").json()["key"] for _ in range(2)]
    UploadLink.objects.filter(key=keys[0]).update(expires_at=timezone.now())

    tasks.delete_expired_links_at_midnight.call_local()

    assert [link.key for link in UploadLink.objects.all()] == [keys[1]]
