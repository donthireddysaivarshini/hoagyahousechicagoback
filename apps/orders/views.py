from django.db import models
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, permissions
from orders.models import ApplicationOrder
from orders.serializers import OrderDetailSerializer


def normalize_us_phone_digits(raw):
    """Extracts 10-digit US phone digits from formatted phone strings."""
    digits = "".join(ch for ch in str(raw or "") if ch.isdigit())
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    return digits


def is_phone_lookup(raw):
    """Returns True when a free-text lookup string looks like a US phone number."""
    text = str(raw or "").strip()
    if not text or "@" in text or any(ch.isalpha() for ch in text):
        return False
    return len(normalize_us_phone_digits(text)) == 10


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
    Lists order history for the currently logged in user, or by order_number / phone / email query params for guest lookup.
    """
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        email = (request.query_params.get("email") or "").strip()
        phone = (request.query_params.get("phone") or "").strip()
        lookup = (request.query_params.get("lookup") or request.query_params.get("order_number") or "").strip()

        base_qs = ApplicationOrder.objects.select_related("user").prefetch_related("items__modifier_snapshots", "payments")

        if phone or (lookup and is_phone_lookup(lookup)):
            phone_digits = normalize_us_phone_digits(phone or lookup)
            if len(phone_digits) != 10:
                return Response(
                    {"error": "Please enter a valid 10-digit US phone number (e.g. 773-891-2416)."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            candidate_rows = ApplicationOrder.objects.select_related("user").filter(
                models.Q(customer_phone__contains=phone_digits[6:])
                | models.Q(user__phone_number__contains=phone_digits[6:])
            ).values_list("id", "customer_phone", "user__phone_number")
            matching_ids = [
                oid for oid, raw_phone, user_phone in candidate_rows
                if normalize_us_phone_digits(raw_phone) == phone_digits
                or normalize_us_phone_digits(user_phone) == phone_digits
            ]
            orders = base_qs.filter(id__in=matching_ids)
        elif email or (lookup and "@" in lookup):
            target_email = email or lookup
            orders = base_qs.filter(
                models.Q(customer_email__iexact=target_email)
                | models.Q(user__email__iexact=target_email)
            )
        elif lookup:
            orders = base_qs.filter(order_number__iexact=lookup)
        elif request.user.is_authenticated:
            orders = base_qs.filter(
                models.Q(user=request.user) | models.Q(customer_email__iexact=request.user.email)
            )
        else:
            return Response(
                {"error": "Please sign in or enter your order number, phone number, or email to view order history."},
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
