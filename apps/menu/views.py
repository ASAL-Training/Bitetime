from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.users.permissions import IsStaff
from services.storage import storage_service

from .models import Allergen, MenuItem
from .serializers import MenuItemSerializer, ThumbnailUploadSerializer

ALLERGEN_LIST = ", ".join(Allergen.values)


@extend_schema(
    parameters=[
        OpenApiParameter(
            "is_available",
            OpenApiTypes.BOOL,
            description="true = only dishes that can be ordered now, false = only sold out ones.",
        ),
        OpenApiParameter(
            "exclude_allergens",
            OpenApiTypes.STR,
            description=f"Comma-separated allergens to avoid, e.g. `gluten,nuts`. "
            f"Dishes containing any of them are left out. Allowed: {ALLERGEN_LIST}.",
        ),
    ]
)
class MenuItemListView(generics.ListAPIView):
    """The menu. Anyone can read it, no login needed."""

    serializer_class = MenuItemSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        items = MenuItem.objects.all()
        params = self.request.query_params

        available = params.get("is_available")
        if available is not None:
            if available.lower() not in ("true", "false"):
                raise ValidationError({"is_available": ["Use true or false."]})
            items = items.filter(is_available=available.lower() == "true")

        exclude = params.get("exclude_allergens")
        if exclude:
            wanted = [a.strip().lower() for a in exclude.split(",") if a.strip()]
            unknown = sorted(set(wanted) - set(Allergen.values))
            if unknown:
                raise ValidationError(
                    {"exclude_allergens": [f"Unknown allergen(s): {', '.join(unknown)}."]}
                )
            # overlap = the dish's allergen list shares at least one value with `wanted`
            items = items.exclude(allergens__overlap=wanted)

        return items


class MenuItemDetailView(generics.RetrieveAPIView):
    """One dish. Anyone can read it."""

    queryset = MenuItem.objects.all()
    serializer_class = MenuItemSerializer
    permission_classes = [AllowAny]


class MenuItemThumbnailView(generics.GenericAPIView):
    """Staff only (waiters and chefs): upload (PUT, multipart form) or remove (DELETE) a photo."""

    queryset = MenuItem.objects.all()
    serializer_class = ThumbnailUploadSerializer
    permission_classes = [IsStaff]
    parser_classes = [MultiPartParser]

    @extend_schema(responses=MenuItemSerializer)
    def put(self, request, pk):
        item = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        old_thumbnail = item.thumbnail
        item.thumbnail = storage_service.upload(
            serializer.validated_data["thumbnail"], "menu-thumbnails"
        )
        item.save(update_fields=["thumbnail", "updated_at"])
        storage_service.delete(old_thumbnail)

        return Response(MenuItemSerializer(item, context={"request": request}).data)

    @extend_schema(request=None, responses={204: None})
    def delete(self, request, pk):
        item = self.get_object()
        storage_service.delete(item.thumbnail)
        item.thumbnail = ""
        item.save(update_fields=["thumbnail", "updated_at"])
        return Response(status=status.HTTP_204_NO_CONTENT)
