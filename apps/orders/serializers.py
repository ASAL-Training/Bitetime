from django.conf import settings
from rest_framework import serializers

from apps.menu.models import MenuItem

from .models import Order, OrderItem


class OrderLineSerializer(serializers.ModelSerializer):
    """One dish of an order, as shown in responses."""

    menu_item_id = serializers.IntegerField(source="menu_item.id", read_only=True)
    name = serializers.CharField(source="menu_item.name", read_only=True)
    line_total = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = OrderItem
        fields = [
            "menu_item_id",
            "name",
            "quantity",
            "special_instructions",
            "unit_price_at_time",
            "line_total",
        ]


class OrderSerializer(serializers.ModelSerializer):
    customer = serializers.CharField(source="customer.username", read_only=True)
    items = OrderLineSerializer(source="lines", many=True, read_only=True)
    total = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = Order
        fields = [
            "id",
            "customer",
            "table_number",
            "status",
            "notes",
            "items",
            "total",
            "estimated_ready_at",
            "queued_at",
            "prep_started_at",
            "ready_at",
            "served_at",
            "created_at",
            "updated_at",
        ]


class OrderLineInputSerializer(serializers.Serializer):
    menu_item = serializers.PrimaryKeyRelatedField(queryset=MenuItem.objects.all())
    quantity = serializers.IntegerField(min_value=1, max_value=20)
    special_instructions = serializers.CharField(
        max_length=255, required=False, allow_blank=True, help_text='For this dish: "no onions"'
    )


class PlaceOrderSerializer(serializers.Serializer):
    """What a customer sends to place an order."""

    table_number = serializers.IntegerField(min_value=1)
    items = OrderLineInputSerializer(many=True, allow_empty=False)
    notes = serializers.CharField(max_length=255, required=False, allow_blank=True)

    def validate_table_number(self, value):
        if value > settings.TABLE_COUNT:
            raise serializers.ValidationError(
                f"There is no table {value}. Tables are numbered 1 to {settings.TABLE_COUNT}."
            )
        return value

    def validate_items(self, items):
        ids = [line["menu_item"].pk for line in items]
        if len(ids) != len(set(ids)):
            raise serializers.ValidationError(
                "List each dish once and use quantity for more than one."
            )
        return items
