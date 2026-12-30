import logging
import uuid
from typing import NamedTuple

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from services.large_files import StorageNotConfigured, create_upload_link

from .exceptions import LargeFilesUnavailable
from .models import UploadLink

logger = logging.getLogger("bitetime.media")

MB = 1024 * 1024


class FileType(NamedTuple):
    folder: str
    extension: str
    max_size: int  # bytes


# The only files that may be uploaded with a link.
FILE_TYPES = {
    "video/mp4": FileType("videos", ".mp4", 500 * MB),
    "video/webm": FileType("videos", ".webm", 500 * MB),
    "application/pdf": FileType("documents", ".pdf", 50 * MB),
}


@transaction.atomic
def request_upload_link(*, user, content_type, size):
    """Create a link for one file. Returns the saved record and the link."""
    file_type = FILE_TYPES[content_type]
    key = f"{file_type.folder}/{uuid.uuid4().hex}{file_type.extension}"
    link = UploadLink.objects.create(
        created_by=user,
        key=key,
        content_type=content_type,
        size=size,
        expires_at=timezone.now() + settings.UPLOAD_LINK_TTL,
    )
    try:
        url = create_upload_link(
            key, content_type=content_type, size=size, expires_in=settings.UPLOAD_LINK_TTL
        )
    except StorageNotConfigured as exc:
        logger.error("large_file_storage_not_configured")
        raise LargeFilesUnavailable from exc

    # The link lets anyone upload, so only the key is logged.
    data = {"key": key, "user_id": user.pk, "username": user.get_username()}
    transaction.on_commit(lambda: logger.info("upload_link_created", extra={"data": data}))
    return link, url


def delete_expired_upload_links():
    """The midnight job. Returns how many were deleted."""
    deleted, _ = UploadLink.objects.filter(expires_at__lte=timezone.now()).delete()
    return deleted
