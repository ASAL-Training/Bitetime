from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.users.permissions import IsCustomer

from .models import Order
from .serializers import OrderSerializer, PlaceOrderSerializer
from .services import place_order


def orders_visible_to(user):
    """Customers see only their own orders. Waiters and chefs can see every order."""
    orders = Order.objects.select_related("customer").prefetch_related("lines__menu_item")
    if user.is_waiter or user.is_chef:
        return orders
    return orders.filter(customer=user)


class OrderListCreateView(generics.ListAPIView):
    """
    GET: customers get their own orders, newest first.
    Waiters and chefs get the active queue (not served yet), oldest first.

    POST (customers only): place an order for a table.
    """

    serializer_class = OrderSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsCustomer()]
        return [IsAuthenticated()]

    def get_queryset(self):
        user = self.request.user
        orders = orders_visible_to(user)
        if user.is_customer:
            return orders
        return orders.filter(status__in=Order.ACTIVE_STATUSES).order_by("created_at")

    @extend_schema(
        request=PlaceOrderSerializer,
        responses={
            201: OrderSerializer,
            409: OpenApiResponse(description="`table_occupied` or `item_unavailable`"),
        },
    )
    def post(self, request):
        serializer = PlaceOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = place_order(customer=request.user, **serializer.validated_data)
        order = orders_visible_to(request.user).get(pk=order.pk)
        return Response(
            OrderSerializer(order, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class OrderDetailView(generics.RetrieveAPIView):
    """One order. Customers can only open their own; staff can open any."""

    serializer_class = OrderSerializer

    def get_queryset(self):
        return orders_visible_to(self.request.user)
