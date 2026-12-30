from django.contrib import admin

from .models import Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    can_delete = False
    readonly_fields = ["menu_item", "quantity", "special_instructions", "unit_price_at_time"]

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ["id", "table_number", "customer", "status", "created_at"]
    list_filter = ["status", ("archived_at", admin.EmptyFieldListFilter)]
    search_fields = ["customer__username"]
    inlines = [OrderItemInline]
    # Orders are placed and moved through the API, which checks the rules
    # (free table, available dishes, allowed status steps). The admin only shows them.
    readonly_fields = [
        "customer",
        "table_number",
        "status",
        "estimated_ready_at",
        "queued_at",
        "prep_started_at",
        "ready_at",
        "served_at",
        "archived_at",
        "created_at",
        "updated_at",
    ]

    def has_add_permission(self, request):
        return False
