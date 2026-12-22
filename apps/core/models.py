from django.db import models


class TimeStampedModel(models.Model):
    """Abstract base: inherit from it to get created_at / updated_at on any model."""

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
