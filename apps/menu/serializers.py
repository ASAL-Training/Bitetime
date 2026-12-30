from rest_framework import serializers

from common.files import IMAGE_TYPES, validate_file
from services.storage import storage_service

from .models import MenuItem


class MenuItemSerializer(serializers.ModelSerializer):
    thumbnail_url = serializers.SerializerMethodField()

    class Meta:
        model = MenuItem
        fields = [
            "id",
            "name",
            "description",
            "price",
            "estimated_prep_minutes",
            "is_available",
            "allergens",
            "thumbnail_url",
        ]

    def get_thumbnail_url(self, item) -> str | None:
        return storage_service.absolute_url(item.thumbnail, self.context.get("request"))


class ThumbnailUploadSerializer(serializers.Serializer):
    thumbnail = serializers.FileField()

    def validate_thumbnail(self, file):
        validate_file(file, max_size_mb=2, allowed_types=IMAGE_TYPES)
        return file
