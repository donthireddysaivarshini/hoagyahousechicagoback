import uuid
from django.conf import settings
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from orders.models import ApplicationOrder
from payments.models import PaymentAttempt
from payments.adapters import CloverPaymentAdapter


class PaymentConfigView(APIView):
    """
    Returns public configuration for the Clover Hosted iFrame SDK.
    Safe to be called by public frontend.
    """
    def get(self, request):
        return Response({
            "apiAccessKey": getattr(settings, "CLOVER_PUBLIC_KEY", ""),
            "merchantId": getattr(settings, "CLOVER_MERCHANT_ID", "RBTV5BG94XV61"),
            "env": getattr(settings, "CLOVER_ENV", "sandbox"),
            "sdkUrl": getattr(settings, "CLOVER_IFRAME_SDK_URL", "https://checkout.sandbox.dev.clover.com/sdk.js"),
            "taxRate": getattr(settings, "CHICAGO_RESTAURANT_TAX_RATE", 0.1025),
            "deliveryRadiusMiles": getattr(settings, "LOCAL_DELIVERY_RADIUS_MILES", 3.0),
            "deliveryFee": getattr(settings, "LOCAL_DELIVERY_FEE", 3.99),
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
