from unittest import mock

import pytest

URL = "/api/v1/health/"


@pytest.mark.django_db
def test_health_is_public(client):
    response = client.get(URL)

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.django_db
def test_health_reports_database_down(client):
    with mock.patch("apps.core.views.connection.cursor", side_effect=Exception("db down")):
        response = client.get(URL)

    assert response.status_code == 503
    assert response.json() == {"status": "database unavailable"}


@pytest.mark.django_db
def test_cors_allows_local_frontend_in_dev(client):
    response = client.get(URL, HTTP_ORIGIN="http://localhost:3000")

    assert response["Access-Control-Allow-Origin"] == "http://localhost:3000"
