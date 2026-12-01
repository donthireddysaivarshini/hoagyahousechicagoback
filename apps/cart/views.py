from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny
from django.conf import settings
from cart.models import Coupon
from cart.services.pricing import PricingEngine
from orders.models import (
    ApplicationOrder,
    ApplicationOrderItem,
    ApplicationOrderItemModifier,
)


class CartCalculateView(APIView):
    """
    Recalculates cart totals, food modifiers, promotional coupons,
    Chicago municipal 10.25% meal tax, and 3.0-mile delivery boundary.
    Accepts both camelCase and snake_case payload structures.
    """
    permission_classes = [AllowAny]

    def post(self, request):
        data = request.data
        items_data = data.get("items", [])
        fulfillment_type = data.get("fulfillmentType") or data.get("fulfillment_type") or "PICKUP"
        delivery_address = data.get("deliveryAddress") or data.get("delivery_address")
        coupon_code = data.get("couponCode") or data.get("coupon_code")
        tip_amount = data.get("tipAmount") or data.get("tip_amount") or 0.0

        calc = PricingEngine.calculate(
            items_data=items_data,
            fulfillment_type=fulfillment_type,
            delivery_address=delivery_address,
            coupon_code=coupon_code,
            tip_amount=tip_amount,
        )

        # If validation errors or delivery out-of-zone exist, reject cleanly
        if calc.get("validationErrors"):
            return Response(
                {
                    "valid": False,
                    "errorCode": "INVALID_MODIFIER_OR_ITEM",
                    "message": calc["validationErrors"][0],
                    "errors": calc["validationErrors"],
                    "breakdown": calc,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        # If delivery address exceeds 3 miles, reject with OUT_OF_DELIVERY_ZONE error
        if calc["fulfillmentType"] == "DELIVERY" and not calc["deliveryEligible"]:
            return Response(
                {
                    "valid": False,
                    "errorCode": "OUT_OF_DELIVERY_ZONE",
                    "message": calc["deliveryMessage"],
                    "calculatedDistanceMiles": calc["deliveryDistanceMiles"],
                    "maxAllowedMiles": calc["maxAllowedMiles"],
                    "suggestedAction": "SWITCH_TO_PICKUP",
                    "breakdown": calc,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(calc, status=status.HTTP_200_OK)


class ValidateCouponView(APIView):
    """
    Validates a promo coupon code against an optional order subtotal.
    """
    permission_classes = [AllowAny]

    def post(self, request):
        code = str(request.data.get("code", "")).strip().upper()
        if not code:
            return Response({"valid": False, "message": "Coupon code is required."}, status=status.HTTP_400_BAD_REQUEST)

        subtotal_dollars = float(request.data.get("subtotal", 0.0))
        subtotal_cents = int(round(subtotal_dollars * 100))

        try:
            coupon = Coupon.objects.get(code=code)
            is_valid, message = coupon.validate_for_subtotal(subtotal_cents)
            if is_valid:
                discount_cents = coupon.calculate_discount_cents(subtotal_cents) if subtotal_cents > 0 else 0
                return Response({
                    "valid": True,
                    "code": coupon.code,
                    "discountType": coupon.discount_type,
                    "discountValue": float(coupon.discount_value),
                    "discountAmount": round(discount_cents / 100.0, 2),
                    "minOrderSubtotal": round(coupon.min_order_subtotal_cents / 100.0, 2),
                    "message": message,
                }, status=status.HTTP_200_OK)
            else:
                return Response({"valid": False, "code": code, "message": message}, status=status.HTTP_400_BAD_REQUEST)
        except Coupon.DoesNotExist:
            return Response({"valid": False, "code": code, "message": f"Coupon code '{code}' does not exist."}, status=status.HTTP_404_NOT_FOUND)


class CreateCheckoutOrderView(APIView):
    """
    Validates cart, enforces 3-mile delivery constraint, creates pending ApplicationOrder,
    and returns verified total ready for Clover payment tokenization charge.
    """
    permission_classes = [AllowAny]

    def post(self, request):
        data = request.data
        items_data = data.get("items", [])
        if not items_data:
            return Response({"error": "Your basket is empty."}, status=status.HTTP_400_BAD_REQUEST)

        # Parse customer info (support nested customer dict or top-level fields)
        customer = data.get("customer") or {}
        customer_name = (customer.get("fullName") or customer.get("name") or data.get("customer_name") or "").strip()
        customer_email = (customer.get("email") or data.get("customer_email") or "").strip()
        customer_phone = (customer.get("phone") or data.get("customer_phone") or "").strip()

        fulfillment_type = data.get("fulfillmentType") or data.get("fulfillment_type") or "PICKUP"
        delivery_address = data.get("deliveryAddress") or data.get("delivery_address")
        coupon_code = data.get("couponCode") or data.get("coupon_code")
        tip_amount = data.get("tipAmount") or data.get("tip_amount") or 0.0
        order_notes = data.get("orderNotes") or data.get("order_notes") or ""

        if not customer_name:
            return Response({"error": "Please provide your full name."}, status=status.HTTP_400_BAD_REQUEST)
        if not customer_phone:
            return Response({"error": "Please provide a contact phone number."}, status=status.HTTP_400_BAD_REQUEST)

        # Calculate and validate cart
        calc = PricingEngine.calculate(
            items_data=items_data,
            fulfillment_type=fulfillment_type,
            delivery_address=delivery_address,
            coupon_code=coupon_code,
            tip_amount=tip_amount,
        )

        if not calc["valid"]:
            errs = calc.get("validationErrors") or []
            msg = errs[0] if errs else (calc["deliveryMessage"] or "Order items or delivery address could not be validated.")
            return Response({"error": msg, "details": calc}, status=status.HTTP_400_BAD_REQUEST)

        # Format delivery address text string for order record
        formatted_address = ""
        if isinstance(delivery_address, dict):
            parts = [
                delivery_address.get("street") or delivery_address.get("street_address") or "",
                delivery_address.get("apt") or delivery_address.get("apartment_suite") or "",
                delivery_address.get("city", "Chicago"),
                delivery_address.get("state", "IL"),
                delivery_address.get("zipCode") or delivery_address.get("postal_code") or "",
            ]
            formatted_address = ", ".join(p for p in parts if p)
        elif isinstance(delivery_address, str):
            formatted_address = delivery_address

        summary = calc["summary"]
        cents = {
            "subtotalCents": summary["subtotalCents"],
            "discountCents": summary["discountCents"],
            "taxCents": summary["taxCents"],
            "deliveryFeeCents": summary["deliveryFeeCents"],
            "tipCents": summary["tipCents"],
            "grandTotalCents": summary["grandTotalCents"],
        }

        order = ApplicationOrder.objects.create(
            user=request.user if request.user.is_authenticated else None,
            customer_name=customer_name,
            customer_email=customer_email,
            customer_phone=customer_phone,
            fulfillment_type=calc["fulfillmentType"],
            delivery_address=formatted_address,
            delivery_distance_miles=calc["deliveryDistanceMiles"],
            subtotal_cents=cents["subtotalCents"],
            tax_cents=cents["taxCents"],
            delivery_fee_cents=cents["deliveryFeeCents"],
            discount_cents=cents["discountCents"],
            tip_cents=cents["tipCents"],
            total_cents=cents["grandTotalCents"],
            order_notes=order_notes,
            status="RECEIVED",
            payment_status="UNPAID",
        )

        # Create Order Items & Immutable Modifier Snapshots
        for item in calc["items"]:
            mod_names = ", ".join(
                f"{m['groupName']}: {m['name']}" if m.get("groupName") else m["name"]
                for m in item["modifiers"]
            )
            order_item = ApplicationOrderItem.objects.create(
                order=order,
                product_id=item["productId"],
                item_name=item["name"],
                variant_id_snapshot=item.get("variantId"),
                variant_name_snapshot=item.get("variantName", ""),
                base_price_cents_snapshot=item["basePriceCents"],
                unit_price_cents=item["unitPriceCents"],
                quantity=item["quantity"],
                modifiers_summary=mod_names,
                line_total_cents=item["lineTotalCents"],
            )
            for mod in item["modifiers"]:
                ApplicationOrderItemModifier.objects.create(
                    order_item=order_item,
                    modifier_option_id=mod["id"],
                    group_name_snapshot=mod.get("groupName", ""),
                    option_name_snapshot=mod["name"],
                    price_cents_snapshot=mod["priceCents"],
                )

        return Response({
            "orderId": order.id,
            "orderNumber": order.order_number,
            "fulfillmentType": order.fulfillment_type,
            "deliveryDistanceMiles": float(order.delivery_distance_miles),
            "summary": calc["summary"],
            "cents": cents,
            "status": order.status,
            "paymentStatus": order.payment_status,
        }, status=status.HTTP_201_CREATED)
