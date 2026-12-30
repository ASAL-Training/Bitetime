from django.contrib import admin

from .models import UploadLink


@admin.register(UploadLink)
class UploadLinkAdmin(admin.ModelAdmin):
    """View only: links are created through the API."""

    list_display = ["key", "created_by", "content_type", "size", "expires_at"]
    list_filter = ["content_type"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
