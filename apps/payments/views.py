import os
import uuid
import requests
from django.conf import settings
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from orders.models import ApplicationOrder
from payments.models import PaymentAttempt


class PaymentConfigView(APIView):
    """
    Returns public configuration for the Clover Hosted iFrame SDK.
    Safe to be called by public frontend.
    """
    def get(self, request):
        return Response({
            "apiAccessKey": settings.CLOVER_PUBLIC_KEY,
            "merchantId": settings.CLOVER_MERCHANT_ID,
            "env": settings.CLOVER_ENV,
            "sdkUrl": settings.CLOVER_IFRAME_SDK_URL,
            "taxRate": settings.CHICAGO_RESTAURANT_TAX_RATE,
            "deliveryRadiusMiles": settings.LOCAL_DELIVERY_RADIUS_MILES,
            "deliveryFee": settings.LOCAL_DELIVERY_FEE,
        })


class ProcessChargeView(APIView):
    """
    Executes payment charge against Clover Ecommerce SCL API using tokenized card.
    """
    def post(self, request):
        token = request.data.get("source")
        amount_cents = request.data.get("amount_cents")
        order_id = request.data.get("order_id")
        idempotency_key = request.data.get("idempotency_key") or str(uuid.uuid4())

        if not token:
            return Response({"error": "Missing payment source token."}, status=status.HTTP_400_BAD_REQUEST)

        if not amount_cents or amount_cents <= 0:
            return Response({"error": "Invalid charge amount."}, status=status.HTTP_400_BAD_REQUEST)

        # Retrieve order if provided
        order = None
        if order_id:
            try:
                order = ApplicationOrder.objects.get(id=order_id)
            except ApplicationOrder.DoesNotExist:
                return Response({"error": f"Order #{order_id} not found."}, status=status.HTTP_404_NOT_FOUND)

        # Prepare SCL charge request
        headers = {
            "Authorization": f"Bearer {settings.CLOVER_PRIVATE_TOKEN}",
            "Content-Type": "application/json",
            "Idempotency-Key": idempotency_key,
        }
        payload = {
            "amount": int(amount_cents),
            "currency": "usd",
            "source": token,
            "ecomind": "ecom",
        }
        if order:
            payload["description"] = f"Hoagy House Order #{order.id}"

        # Send to Clover SCL API
        scl_url = f"{settings.CLOVER_ECOMMERCE_API_URL}/v1/charges"
        try:
            res = requests.post(scl_url, headers=headers, json=payload, timeout=15)
            data = res.json()
        except requests.RequestException as e:
            return Response(
                {"error": "Failed to connect to Clover Payment Gateway.", "details": str(e)},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        # Record payment attempt
        charge_id = data.get("id")
        charge_status = data.get("status", "failed")
        paid = data.get("paid", False)

        payment_attempt = PaymentAttempt.objects.create(
            order=order,
            clover_charge_id=charge_id or "",
            source_token=token[:12] + "...",  # Redact full token in DB
            amount_cents=amount_cents,
            status=charge_status,
            idempotency_key=idempotency_key,
            raw_response=data,
            error_message="" if paid else str(data.get("error", "")),
        )

        if res.status_code == 200 and paid:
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
            }, status=status.HTTP_200_OK)
        else:
            error_detail = data.get("error", {}).get("message", "Payment declined by issuing bank.")
            if order:
                order.payment_status = "FAILED"
                order.save()
            return Response({
                "success": False,
                "status": "declined",
                "error": error_detail,
                "code": data.get("error", {}).get("code", "card_declined"),
            }, status=status.HTTP_400_BAD_REQUEST)
