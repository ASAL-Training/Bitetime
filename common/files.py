"""Helpers for uploaded files."""

import uuid
from pathlib import PurePath

from django.core.exceptions import ValidationError

IMAGE_TYPES = ["image/jpeg", "image/png", "image/webp"]


def unique_filename(original_name):
    """Random name that keeps the extension: 'Me.PNG' -> '3f2b...9c.png'.

    Never trust the name the user sent: it can clash with other files or contain odd characters.
    """
    extension = PurePath(original_name).suffix.lower()
    return f"{uuid.uuid4().hex}{extension}"


def validate_file(file, *, max_size_mb, allowed_types):
    """Raise ValidationError if the upload is too big or not an allowed type."""
    if file.size > max_size_mb * 1024 * 1024:
        raise ValidationError(f"File is too large. Maximum size is {max_size_mb} MB.")
    content_type = getattr(file, "content_type", None)
    if content_type not in allowed_types:
        raise ValidationError(f"Unsupported file type. Allowed: {', '.join(allowed_types)}.")
