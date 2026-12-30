from rest_framework import status

from apps.core.exceptions import DomainError


class LargeFilesUnavailable(DomainError):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_code = "storage_not_configured"
    default_detail = "Large file uploads are not set up on this server."
