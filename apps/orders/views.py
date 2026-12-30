from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.users.permissions import IsCustomer, IsStaff

from .models import Order
from .serializers import OrderSerializer, PlaceOrderSerializer
from .services import change_status, place_order


def orders_visible_to(user):
    """Customers see only their own orders. Waiters and chefs can see every order."""
    orders = Order.objects.select_related("customer").prefetch_related("lines__menu_item")
    if user.is_waiter or user.is_chef:
        return orders
    return orders.filter(customer=user)


class OrderListCreateView(generics.ListAPIView):
    """
    GET: customers get their own orders, newest first. Archived orders (served before last
    midnight) are left out; add ?archived=true to see those instead.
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
            archived = self.request.query_params.get("archived", "false").lower()
            if archived not in ("true", "false"):
                raise ValidationError({"archived": ["Use true or false."]})
            return orders.filter(archived_at__isnull=archived == "false")
        return orders.filter(status__in=Order.ACTIVE_STATUSES).order_by("created_at")

    @extend_schema(
        parameters=[
            OpenApiParameter(
                "archived",
                OpenApiTypes.BOOL,
                description="Customers only. true = your archived orders. Default: false.",
            )
        ]
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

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


class ChangeStatusView(generics.GenericAPIView):
    """Base for the four status endpoints. Which role may do which step is in services.py."""

    serializer_class = OrderSerializer
    permission_classes = [IsStaff]
    new_status = None

    @extend_schema(
        request=None,
        responses={
            200: OrderSerializer,
            409: OpenApiResponse(description="`invalid_transition`"),
        },
    )
    def patch(self, request, pk):
        change_status(order_id=pk, new_status=self.new_status, user=request.user)
        order = orders_visible_to(request.user).get(pk=pk)
        return Response(self.get_serializer(order).data)


class QueueOrderView(ChangeStatusView):
    """Waiter: send a PLACED order to the kitchen. It becomes QUEUED."""

    new_status = Order.Status.QUEUED


class StartPrepView(ChangeStatusView):
    """Chef: start cooking a QUEUED order. It becomes IN_PREP."""

    new_status = Order.Status.IN_PREP


class MarkReadyView(ChangeStatusView):
    """Chef: the food is done. An IN_PREP order becomes READY."""

    new_status = Order.Status.READY


class ServeOrderView(ChangeStatusView):
    """Waiter: bring a READY order to the table. It becomes SERVED and the table is free again."""

    new_status = Order.Status.SERVED
