"""
One error format for the whole API.

Every error response looks like this, whatever went wrong:

    {
        "error": {
            "code": "validation_error",
            "message": "Invalid input.",
            "details": {"email": ["This field is required."]}
        }
    }

- code:    short machine-readable string the frontend can switch on
- message: human-readable sentence
- details: field errors for validation errors, extra facts for a DomainError, otherwise null

Turned on in settings with REST_FRAMEWORK["EXCEPTION_HANDLER"].
"""

import logging

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

logger = logging.getLogger(__name__)


class DomainError(exceptions.APIException):
    """
    Base class for broken business rules, e.g. "this table is taken".

    Subclasses set default_code and default_detail. `details` is an optional dict
    with facts the frontend can use without reading the message.
    """

    status_code = status.HTTP_409_CONFLICT
    default_code = "conflict"
    default_detail = "This action is not possible right now."

    def __init__(self, message=None, *, details=None):
        super().__init__(message)
        self.details = details


def error_body(code, message, details=None):
    return {"error": {"code": code, "message": message, "details": details}}


def custom_exception_handler(exc, context):
    # model.full_clean() and validators raise Django's ValidationError: treat it like DRF's.
    if isinstance(exc, DjangoValidationError):
        exc = exceptions.ValidationError(
            exc.message_dict if hasattr(exc, "error_dict") else exc.messages
        )

    # Let DRF build the response first (status code and headers such as WWW-Authenticate).
    response = drf_exception_handler(exc, context)

    if response is None:
        # Not an API error: a bug. Log it with the traceback.
        logger.exception("Unhandled error in %s", context.get("view"), exc_info=exc)
        if settings.DEBUG:
            return None  # show Django's debug page while developing
        return Response(
            error_body("server_error", "Something went wrong on our side."),
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    if isinstance(exc, exceptions.ValidationError):
        response.data = error_body("validation_error", "Invalid input.", response.data)
        return response

    if isinstance(exc, Http404):
        code = "not_found"
    elif isinstance(exc, PermissionDenied):
        code = "permission_denied"
    else:
        code = getattr(exc, "default_code", "error")

    message = response.data.get("detail", str(exc)) if isinstance(response.data, dict) else exc
    details = exc.details if isinstance(exc, DomainError) else None
    response.data = error_body(code, str(message), details)
    return response
