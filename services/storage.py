"""
File storage service.

Where files go is decided in settings (STORAGES), not here:
- development: the local media/ folder
- production:  Amazon S3 or any S3-compatible service (MinIO, Cloudflare R2,
  DigitalOcean Spaces) through django-storages, when USE_S3=True

Usage:
    from services.storage import storage_service

    key = storage_service.upload(file, folder="avatars")  # save the key in the database
    url = storage_service.url(key)                         # link to send to the client
    storage_service.delete(key)
"""

from django.core.files.storage import default_storage

from common.files import unique_filename


class StorageService:
    def __init__(self, storage=None):
        self.storage = storage or default_storage

    def upload(self, file, folder):
        """Save the file under folder/ with a random name. Returns its key (path in the storage)."""
        return self.storage.save(f"{folder}/{unique_filename(file.name)}", file)

    def url(self, key):
        """Public (or signed, on private S3 buckets) URL of the file, or None if there is no key."""
        return self.storage.url(key) if key else None

    def absolute_url(self, key, request=None):
        """Like url(), but a full link: local storage gives "/media/...", S3 already gives one."""
        url = self.url(key)
        if url and request and url.startswith("/"):
            return request.build_absolute_uri(url)
        return url

    def delete(self, key):
        """Delete the file. Does nothing if there is no key or the file is already gone."""
        if key and self.storage.exists(key):
            self.storage.delete(key)


storage_service = StorageService()
