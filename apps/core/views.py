from django.db import connection
from django.http import JsonResponse
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .exceptions import error_body


@extend_schema(
    tags=["health"],
    responses={
        200: inline_serializer("Health", {"status": serializers.CharField()}),
        503: inline_serializer("HealthDown", {"status": serializers.CharField()}),
    },
)
@api_view(["GET"])
@permission_classes([AllowAny])
@throttle_classes([])
def health(request):
    """Check that the API is up and can reach the database (used by load balancers)."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except Exception:
        return Response({"status": "database unavailable"}, status=503)
    return Response({"status": "ok"})


# Django-level errors (unknown URL, crash outside a DRF view) also answer in the API's
# error format. Django only uses these when DEBUG is False. Wired up in config/urls.py.


def not_found(request, exception=None):
    return JsonResponse(error_body("not_found", "This URL does not exist."), status=404)


def server_error(request):
    return JsonResponse(error_body("server_error", "Something went wrong on our side."), status=500)
