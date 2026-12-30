from django.contrib.auth.models import AbstractUser
from django.db import models

from apps.core.models import TimeStampedModel


class User(AbstractUser):
    """
    Project user model: Django's User plus a unique email and a role.

    Customers sign up themselves through the API. Waiters and chefs are staff
    accounts, created by an admin (Django admin) or by the seed_data command.
    """

    class Role(models.TextChoices):
        CUSTOMER = "CUSTOMER", "Customer"
        WAITER = "WAITER", "Waiter"
        CHEF = "CHEF", "Chef"

    email = models.EmailField(unique=True)
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.CUSTOMER)

    @property
    def is_customer(self):
        return self.role == self.Role.CUSTOMER

    @property
    def is_waiter(self):
        return self.role == self.Role.WAITER

    @property
    def is_chef(self):
        return self.role == self.Role.CHEF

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
