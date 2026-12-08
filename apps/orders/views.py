from django.db import models
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, permissions
from orders.models import ApplicationOrder
from orders.serializers import OrderDetailSerializer


def get_order_by_lookup(lookup):
    """
    Finds order by numeric primary key or order_number string (e.g. HH-2611-8F92).
    """
    qs = ApplicationOrder.objects.prefetch_related("items__modifier_snapshots", "payments")
    if str(lookup).isdigit():
        return qs.filter(id=int(lookup)).first()
    return qs.filter(order_number__iexact=lookup).first()


class OrderDetailView(APIView):
    """
    Fetches comprehensive order details by ID or order_number.
    Publicly accessible to support customer tracking.
    """
    def get(self, request, lookup):
        order = get_order_by_lookup(lookup)
        if not order:
            return Response({"error": f"Order '{lookup}' not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = OrderDetailSerializer(order)
        return Response(serializer.data, status=status.HTTP_200_OK)


class OrderHistoryView(APIView):
    """
    Lists order history for the currently logged in user, or by email / order_number query params for guest lookup.
    """
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        email = (request.query_params.get("email") or "").strip()
        lookup = (request.query_params.get("lookup") or request.query_params.get("order_number") or "").strip()

        if lookup:
            orders = ApplicationOrder.objects.filter(
                order_number__iexact=lookup
            ).prefetch_related("items__modifier_snapshots", "payments")
        elif email:
            orders = ApplicationOrder.objects.filter(
                customer_email__iexact=email
            ).prefetch_related("items__modifier_snapshots", "payments")
        elif request.user.is_authenticated:
            orders = ApplicationOrder.objects.filter(
                models.Q(user=request.user) | models.Q(customer_email__iexact=request.user.email)
            ).prefetch_related("items__modifier_snapshots", "payments")
        else:
            return Response(
                {"error": "Please sign in or enter your order number or email to view order history."},
                status=status.HTTP_400_BAD_REQUEST
            )

        serializer = OrderDetailSerializer(orders, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class OrderStatusTransitionView(APIView):
    """
    Kitchen staff endpoint to progress order along the finite state machine:
    RECEIVED -> CONFIRMED -> PREPARING -> READY_FOR_PICKUP / OUT_FOR_DELIVERY -> COMPLETED
    """
    permission_classes = [permissions.IsAdminUser]

    def post(self, request, lookup):
        order = get_order_by_lookup(lookup)
        if not order:
            return Response({"error": f"Order '{lookup}' not found."}, status=status.HTTP_404_NOT_FOUND)

        target_status = request.data.get("status")
        reason = request.data.get("reason", "")

        valid_transitions = {
            "CONFIRMED": order.mark_confirmed,
            "PREPARING": order.mark_preparing,
            "READY": order.mark_ready,
            "READY_FOR_PICKUP": order.mark_ready,
            "OUT_FOR_DELIVERY": order.mark_ready,
            "COMPLETED": order.mark_completed,
            "CANCELLED": lambda: order.mark_cancelled(reason=reason),
        }

        if target_status not in valid_transitions:
            return Response({
                "error": f"Invalid target status '{target_status}'. Allowed: {list(valid_transitions.keys())}"
            }, status=status.HTTP_400_BAD_REQUEST)

        valid_transitions[target_status]()
        order.refresh_from_db()

        return Response({
            "success": True,
            "order_number": order.order_number,
            "status": order.status,
            "statusLabel": order.status_label,
            "payment_status": order.payment_status,
        }, status=status.HTTP_200_OK)


class OrderReceiptView(APIView):
    """
    Returns printable Kitchen Order Ticket (KOT) format.
    """
    def get(self, request, lookup):
        order = get_order_by_lookup(lookup)
        if not order:
            return Response({"error": f"Order '{lookup}' not found."}, status=status.HTTP_404_NOT_FOUND)

        return Response({
            "order_number": order.order_number,
            "ticket": order.get_kot_ticket(),
        }, status=status.HTTP_200_OK)
