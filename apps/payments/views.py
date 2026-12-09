import json
import uuid
from django.conf import settings
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView
from rest_framework.response import Response
from orders.models import ApplicationOrder
from orders.serializers import OrderDetailSerializer
from payments.models import PaymentAttempt
from payments.adapters import CloverPaymentAdapter


def _mark_hosted_order_paid(order, clover_payment: dict, checkout_session_id: str = ""):
    """
    Marks a Hosted Checkout PaymentAttempt and ApplicationOrder as confirmed/paid idempotently.
    """
    payment_id = clover_payment.get("id", "")
    clover_order_id = (clover_payment.get("order") or {}).get("id", "") or order.clover_order_id
    card_tx = clover_payment.get("cardTransaction") or {}
    card_brand = str(card_tx.get("cardType") or "card").lower()
    card_last4 = str(card_tx.get("last4") or "")[-4:]

    attempt = None
    if checkout_session_id:
        attempt = PaymentAttempt.objects.filter(order=order, source_token=checkout_session_id).first()
    if attempt is None:
        attempt = PaymentAttempt.objects.filter(order=order, status="pending").first()

    if attempt:
        attempt.clover_charge_id = payment_id or attempt.clover_charge_id
        attempt.status = "succeeded"
        attempt.card_brand = card_brand or attempt.card_brand
        attempt.card_last4 = card_last4 or attempt.card_last4
        attempt.raw_response = clover_payment
        attempt.save()
    else:
        PaymentAttempt.objects.get_or_create(
            idempotency_key=f"hc-paid-{order.id}-{payment_id or uuid.uuid4().hex[:10]}",
            defaults={
                "order": order,
                "clover_charge_id": payment_id,
                "source_token": checkout_session_id or "hosted_checkout",
                "amount_cents": int(order.total_cents),
                "status": "succeeded",
                "card_brand": card_brand,
                "card_last4": card_last4,
                "raw_response": clover_payment,
            },
        )

    if clover_order_id:
        order.clover_order_id = clover_order_id
    order.status = "CONFIRMED"
    order.payment_status = "PAID"
    order.save(update_fields=["clover_order_id", "status", "payment_status", "updated_at"])


class PaymentConfigView(APIView):
    """
    Returns public payment & dynamic store pricing configuration for Hoagy House Checkout.
    Safe to be called by public frontend.
    """
    permission_classes = [AllowAny]

    def get(self, request):
        from content.models import SiteSettings
        pricing_cfg = SiteSettings.get_pricing_config()
        return Response({
            "apiAccessKey": getattr(settings, "CLOVER_PUBLIC_KEY", ""),
            "merchantId": getattr(settings, "CLOVER_MERCHANT_ID", "RBTV5BG94XV61"),
            "env": getattr(settings, "CLOVER_ENV", "sandbox"),
            "sdkUrl": getattr(settings, "CLOVER_IFRAME_SDK_URL", "https://checkout.sandbox.dev.clover.com/sdk.js"),
            "paymentFlow": "hosted_checkout",
            "hostedCheckoutSupported": True,
            "taxRate": pricing_cfg["tax_rate"],
            "taxRatePercent": pricing_cfg["tax_rate_percent"],
            "deliveryRadiusMiles": pricing_cfg["delivery_radius_miles"],
            "deliveryFee": pricing_cfg["delivery_fee"],
            "minDeliverySubtotal": pricing_cfg["min_delivery_subtotal"],
        })


class ProcessChargeView(APIView):
    """
    Executes payment charge using CloverPaymentAdapter with tokenized card.
    Guarantees strict idempotency to prevent accidental customer double-billing.
    Protected with rate throttling to prevent card-testing attacks.
    """
    throttle_scope = "payment"
    def post(self, request):
        token = request.data.get("source") or request.data.get("token")
        raw_amount_cents = request.data.get("amount_cents")
        order_id = request.data.get("order_id")
        idempotency_key = request.data.get("idempotency_key") or str(uuid.uuid4())

        if not token:
            return Response({"error": "Missing payment source token."}, status=status.HTTP_400_BAD_REQUEST)

        # Check for existing idempotent attempt before checking order paid status
        existing_attempt = PaymentAttempt.objects.filter(idempotency_key=idempotency_key).first()
        if existing_attempt:
            # Replay previous result
            if existing_attempt.status in ("succeeded", "confirmed"):
                return Response({
                    "success": True,
                    "charge_id": existing_attempt.clover_charge_id,
                    "status": "confirmed",
                    "replayed": True,
                    "message": "Payment already confirmed for this transaction.",
                    "order_id": existing_attempt.order.id if existing_attempt.order else None,
                }, status=status.HTTP_200_OK)
            else:
                return Response({
                    "success": False,
                    "status": "declined",
                    "replayed": True,
                    "error": existing_attempt.error_message or "Previous charge attempt was declined.",
                }, status=status.HTTP_400_BAD_REQUEST)

        # Retrieve order if provided so total_cents is authoritative on the server
        order = None
        if order_id is not None:
            try:
                order = ApplicationOrder.objects.get(id=order_id)
            except (ApplicationOrder.DoesNotExist, ValueError, TypeError):
                return Response({"error": f"Order #{order_id} not found."}, status=status.HTTP_404_NOT_FOUND)

            if order.payment_status == "PAID":
                return Response(
                    {"error": f"Order #{order.id} is already paid."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        parsed_client_amount = None
        if raw_amount_cents is not None:
            try:
                parsed_client_amount = int(raw_amount_cents)
            except (ValueError, TypeError):
                return Response({"error": "Invalid charge amount."}, status=status.HTTP_400_BAD_REQUEST)
            if parsed_client_amount <= 0:
                return Response({"error": "Invalid charge amount."}, status=status.HTTP_400_BAD_REQUEST)

        if order is not None:
            if parsed_client_amount is not None and parsed_client_amount != int(order.total_cents):
                return Response(
                    {
                        "error": "Charge amount does not match server order total.",
                        "expected_amount_cents": int(order.total_cents),
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            amount_cents = int(order.total_cents)
        else:
            if not parsed_client_amount or parsed_client_amount <= 0:
                return Response({"error": "Invalid charge amount."}, status=status.HTTP_400_BAD_REQUEST)
            amount_cents = parsed_client_amount

        # Execute charge through Clover adapter
        adapter = CloverPaymentAdapter()
        metadata = {
            "order_number": f"HH-{order.id:04d}" if order else "DIRECT",
            "customer_email": order.customer_email if order else "",
            "fulfillment": order.fulfillment_type if order else "PICKUP",
        }

        result = adapter.process_charge(
            amount_cents=amount_cents,
            token=token,
            idempotency_key=idempotency_key,
            metadata=metadata,
        )

        charge_id = result.get("charge_id", "")
        paid = result.get("paid", False)
        card_brand = result.get("card_brand", "")
        card_last4 = result.get("card_last4", "")
        error_msg = result.get("error_message", "")

        # Record payment transaction
        payment_attempt = PaymentAttempt.objects.create(
            order=order,
            clover_charge_id=charge_id,
            source_token=token[:12] + "...",
            amount_cents=amount_cents,
            status="succeeded" if paid else "failed",
            idempotency_key=idempotency_key,
            card_brand=card_brand,
            card_last4=card_last4,
            raw_response=result.get("raw_response", {}),
            error_message=error_msg,
        )

        if paid:
            if order:
                order.status = "CONFIRMED"
                order.payment_status = "PAID"
                order.save()

            return Response({
                "success": True,
                "charge_id": charge_id,
                "status": "confirmed",
                "message": "Payment processed successfully!",
                "order_id": order.id if order else None,
                "card_brand": card_brand,
                "card_last4": card_last4,
            }, status=status.HTTP_200_OK)
        else:
            if order:
                order.payment_status = "FAILED"
                order.save()

            return Response({
                "success": False,
                "status": "declined",
                "error": error_msg or "Card declined by issuing bank.",
                "code": "card_declined",
            }, status=status.HTTP_400_BAD_REQUEST)


class CreateHostedCheckoutView(APIView):
    """
    Creates a Clover Hosted Checkout session (supports Cards, Google Pay & Apple Pay on Clover).
    """
    permission_classes = [AllowAny]
    throttle_scope = "payment"

    def post(self, request):
        order_id = request.data.get("order_id")
        order_number = request.data.get("order_number")
        order = None
        if order_id is not None:
            order = ApplicationOrder.objects.filter(id=order_id).first()
        elif order_number:
            order = ApplicationOrder.objects.filter(order_number__iexact=str(order_number)).first()

        if not order:
            return Response({"error": "Order not found."}, status=status.HTTP_404_NOT_FOUND)
        if order.payment_status == "PAID":
            return Response({"error": f"Order {order.order_number} is already paid."}, status=status.HTTP_400_BAD_REQUEST)

        public_https = getattr(settings, "FRONTEND_PUBLIC_HTTPS_URL", "").rstrip("/")
        success_url = str(request.data.get("success_url") or "")
        failure_url = str(request.data.get("failure_url") or "")
        cancel_url = str(request.data.get("cancel_url") or "")

        if public_https.startswith("https://"):
            if not success_url.startswith("https://"):
                success_url = f"{public_https}/confirmation?order={order.order_number}"
            if not failure_url.startswith("https://"):
                failure_url = f"{public_https}/checkout?clover_status=failed&order={order.order_number}"
            if not cancel_url.startswith("https://"):
                cancel_url = f"{public_https}/checkout?clover_status=cancelled&order={order.order_number}"

        adapter = CloverPaymentAdapter()
        result = adapter.create_hosted_checkout(
            order=order,
            success_url=success_url,
            failure_url=failure_url,
            cancel_url=cancel_url,
        )

        if not result.get("success"):
            return Response(
                {"success": False, "error": result.get("error_message") or "Could not create Clover checkout session."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        session_id = result.get("checkout_session_id") or uuid.uuid4().hex
        PaymentAttempt.objects.get_or_create(
            idempotency_key=f"hc-{order.id}-{session_id[:40]}",
            defaults={
                "order": order,
                "source_token": session_id[:128],
                "amount_cents": int(order.total_cents),
                "status": "pending",
                "raw_response": result.get("raw_response", {}),
            },
        )

        return Response({
            "success": True,
            "checkoutUrl": result["checkout_url"],
            "checkoutSessionId": session_id,
            "hasHttpsRedirect": result.get("has_https_redirect", False),
            "orderId": order.id,
            "orderNumber": order.order_number,
            "env": getattr(settings, "CLOVER_ENV", "sandbox"),
        }, status=status.HTTP_200_OK)


class VerifyHostedCheckoutView(APIView):
    """
    Polls or verifies whether a pending Clover Hosted Checkout order has been paid.
    Safe to poll from client checkout/confirmation views.
    """
    permission_classes = [AllowAny]

    def post(self, request):
        order_id = request.data.get("order_id")
        order_number = request.data.get("order_number")
        checkout_session_id = str(request.data.get("checkout_session_id") or "")
        clover_payment_id = str(request.data.get("clover_payment_id") or request.data.get("paymentId") or "")
        clover_order_id = str(request.data.get("clover_order_id") or request.data.get("orderId") or "")

        order = None
        if order_id is not None:
            order = ApplicationOrder.objects.prefetch_related("items__modifier_snapshots", "payments").filter(id=order_id).first()
        elif order_number:
            order = ApplicationOrder.objects.prefetch_related("items__modifier_snapshots", "payments").filter(order_number__iexact=str(order_number)).first()

        if not order:
            return Response({"error": "Order not found."}, status=status.HTTP_404_NOT_FOUND)

        if order.payment_status == "PAID":
            return Response({
                "paid": True,
                "status": order.status,
                "paymentStatus": order.payment_status,
                "order": OrderDetailSerializer(order).data,
            }, status=status.HTTP_200_OK)

        min_created_ms = int(order.created_at.timestamp() * 1000)
        pending_attempt = PaymentAttempt.objects.filter(order=order, status="pending").order_by("-created_at").first()
        if pending_attempt:
            min_created_ms = int(pending_attempt.created_at.timestamp() * 1000)

        claimed_ids = set(
            PaymentAttempt.objects.filter(status="succeeded")
            .exclude(clover_charge_id__isnull=True)
            .exclude(clover_charge_id="")
            .values_list("clover_charge_id", flat=True)
        )

        adapter = CloverPaymentAdapter()
        matched_payment = adapter.find_hosted_checkout_payment(
            order=order,
            min_created_ms=min_created_ms,
            claimed_payment_ids=claimed_ids,
            clover_payment_id=clover_payment_id,
            clover_order_id=clover_order_id,
        )

        if matched_payment:
            _mark_hosted_order_paid(order, matched_payment, checkout_session_id=checkout_session_id)
            order.refresh_from_db()
            return Response({
                "paid": True,
                "status": order.status,
                "paymentStatus": order.payment_status,
                "order": OrderDetailSerializer(order).data,
            }, status=status.HTTP_200_OK)

        return Response({
            "paid": False,
            "status": order.status,
            "paymentStatus": order.payment_status,
        }, status=status.HTTP_200_OK)


class CloverWebhookView(APIView):
    """
    Production webhook receiver for Clover Hosted Checkout notifications.
    Verifies X-Clover-Hmac-SHA256 using CLOVER_WEBHOOK_SECRET when configured.
    """
    permission_classes = [AllowAny]

    def post(self, request):
        adapter = CloverPaymentAdapter()
        sig = request.headers.get("X-Clover-Hmac-SHA256", "")
        if adapter.webhook_secret and not adapter.verify_webhook_signature(request.body, sig):
            return Response({"error": "Invalid Clover webhook signature."}, status=status.HTTP_401_UNAUTHORIZED)

        try:
            payload = json.loads(request.body.decode("utf-8") or "{}")
        except (ValueError, UnicodeDecodeError):
            return Response({"error": "Invalid JSON webhook payload."}, status=status.HTTP_400_BAD_REQUEST)

        payment_id = str(payload.get("paymentId") or payload.get("id") or "")
        clover_order_id = str(payload.get("orderId") or "")
        webhook_status = str(payload.get("status") or "").upper()

        if webhook_status not in ("APPROVED", "PAID", "SUCCESS") and not payment_id:
            return Response({"received": True}, status=status.HTTP_200_OK)

        unpaid_orders = ApplicationOrder.objects.filter(payment_status="UNPAID").order_by("-created_at")[:20]
        claimed_ids = set(
            PaymentAttempt.objects.filter(status="succeeded")
            .exclude(clover_charge_id__isnull=True)
            .exclude(clover_charge_id="")
            .values_list("clover_charge_id", flat=True)
        )

        for order in unpaid_orders:
            matched_payment = adapter.find_hosted_checkout_payment(
                order=order,
                min_created_ms=int(order.created_at.timestamp() * 1000),
                claimed_payment_ids=claimed_ids,
                clover_payment_id=payment_id,
                clover_order_id=clover_order_id,
            )
            if matched_payment:
                _mark_hosted_order_paid(order, matched_payment)
                return Response({"received": True, "confirmedOrder": order.order_number}, status=status.HTTP_200_OK)

        return Response({"received": True}, status=status.HTTP_200_OK)
