"""
Errors of the ordering rules (not input mistakes).

They are DRF APIExceptions, so the central handler in apps/core/exceptions.py
turns them into the usual {"error": {"code", "message", "details"}} response.
"""

from rest_framework import status
from rest_framework.exceptions import APIException


class TableOccupied(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "table_occupied"
    default_detail = "This table already has an active order."


class ItemUnavailable(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "item_unavailable"
    default_detail = "Some dishes in the order are not available right now."
