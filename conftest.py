import pytest


@pytest.fixture(autouse=True)
def fast_passwords(settings):
    """Real password hashing is slow on purpose. Tests use a fast one; the app is not affected."""
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
