from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel


class UploadLink(TimeStampedModel):
    """
    A temporary upload link that was given to a staff member.

    The link itself is a secret, so it is not saved. Deleted by the midnight job after it
    expires; the uploaded file stays in the bucket.
    """

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="upload_links"
    )
    key = models.CharField(max_length=255, unique=True)  # where the file goes in the bucket
    content_type = models.CharField(max_length=100)
    size = models.PositiveBigIntegerField(help_text="In bytes.")
    expires_at = models.DateTimeField(db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.key
