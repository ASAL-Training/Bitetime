import pytest
from django.core.management import call_command
from rest_framework.test import APIClient


@pytest.mark.parametrize("url", ["/api/schema/", "/api/docs/", "/api/redoc/"])
def test_api_docs_are_served(url):
    assert APIClient().get(url).status_code == 200


def test_schema_has_no_warnings(tmp_path):
    # Fails if a view is missing the info drf-spectacular needs to document it.
    call_command("spectacular", "--validate", "--fail-on-warn", "--file", str(tmp_path / "s.yml"))
