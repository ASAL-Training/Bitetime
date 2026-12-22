from django.contrib.auth.models import AbstractUser
from django.db import models

from apps.core.models import TimeStampedModel


class User(AbstractUser):
    """
    Project user model. Starts identical to Django's User, plus a unique email.
    Add fields here as the project needs them.
    """

    email = models.EmailField(unique=True)

    def __str__(self):
        return self.username


class Profile(TimeStampedModel):
    """Public profile details, kept apart from login data."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    bio = models.TextField(blank=True)
    # Key of the file in storage (services/storage.py), not a URL: URLs change with the storage.
    avatar = models.CharField(max_length=255, blank=True)

    def __str__(self):
        return f"Profile of {self.user}"
