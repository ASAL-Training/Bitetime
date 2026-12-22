import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import IntegrityError

User = get_user_model()


def test_project_uses_custom_user_model():
    assert settings.AUTH_USER_MODEL == "users.User"
    assert User._meta.app_label == "users"


@pytest.mark.django_db
def test_create_user_hashes_password():
    user = User.objects.create_user(username="alice", email="a@example.com", password="pw-123456")
    assert user.password != "pw-123456"
    assert user.check_password("pw-123456")


@pytest.mark.django_db
def test_email_is_unique():
    User.objects.create_user(username="alice", email="a@example.com", password="x")
    with pytest.raises(IntegrityError):
        User.objects.create_user(username="bob", email="a@example.com", password="x")
