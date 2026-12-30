import pytest
from huey.contrib.djhuey import HUEY


@pytest.fixture(autouse=True)
def fast_passwords(settings):
    """Real password hashing is slow on purpose. Tests use a fast one; the app is not affected."""
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


@pytest.fixture(autouse=True)
def background_jobs_run_immediately(monkeypatch):
    """Run background jobs right away and in memory, so tests don't need the worker."""
    monkeypatch.setattr(HUEY, "immediate", True)
