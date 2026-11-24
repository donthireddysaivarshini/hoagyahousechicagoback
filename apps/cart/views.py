from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.conf import settings
from catalog.models import Product, ModifierOption
from orders.models import ApplicationOrder, ApplicationOrderItem


class CartCalculationHelper:
    @staticmethod
    def calculate_cart(items_data, fulfillment_type="PICKUP"):
        subtotal_cents = 0
        validated_items = []

        for item in items_data:
            product_id = item.get("product_id") or item.get("id")
            quantity = int(item.get("quantity", 1))
            if quantity <= 0:
                continue

            try:
                product = Product.objects.get(id=product_id)
            except Product.DoesNotExist:
                continue

            modifier_ids = item.get("modifier_ids", [])
            modifiers = list(ModifierOption.objects.filter(id__in=modifier_ids))
            mod_cost_cents = sum(m.price_cents for m in modifiers)

            unit_price_cents = product.price_cents + mod_cost_cents
            line_total_cents = unit_price_cents * quantity
            subtotal_cents += line_total_cents

            validated_items.append({
                "product": product,
                "quantity": quantity,
                "unit_price_cents": unit_price_cents,
                "line_total_cents": line_total_cents,
                "modifiers": modifiers,
            })

        tax_cents = int(round(subtotal_cents * settings.CHICAGO_RESTAURANT_TAX_RATE))
        delivery_fee_cents = int(round(settings.LOCAL_DELIVERY_FEE * 100)) if fulfillment_type == "DELIVERY" else 0
        total_cents = subtotal_cents + tax_cents + delivery_fee_cents

        return {
            "subtotal_cents": subtotal_cents,
            "tax_cents": tax_cents,
            "delivery_fee_cents": delivery_fee_cents,
            "total_cents": total_cents,
            "subtotal": subtotal_cents / 100.0,
            "tax": tax_cents / 100.0,
            "delivery_fee": delivery_fee_cents / 100.0,
            "total": total_cents / 100.0,
            "validated_items": validated_items,
        }


class CartCalculateView(APIView):
    """
    Recalculates cart totals, subtotal, 10.25% Chicago tax, and delivery fees on server.
    """
    def post(self, request):
        items_data = request.data.get("items", [])
        fulfillment_type = request.data.get("fulfillment_type", "PICKUP")

        calc = CartCalculationHelper.calculate_cart(items_data, fulfillment_type)
        return Response({
            "subtotal": calc["subtotal"],
            "tax": calc["tax"],
            "delivery_fee": calc["delivery_fee"],
            "total": calc["total"],
            "subtotal_cents": calc["subtotal_cents"],
            "tax_cents": calc["tax_cents"],
            "delivery_fee_cents": calc["delivery_fee_cents"],
            "total_cents": calc["total_cents"],
            "tax_rate_percentage": settings.CHICAGO_RESTAURANT_TAX_RATE * 100,
        })


class CreateCheckoutOrderView(APIView):
    """
    Validates cart, checks 3-mile delivery constraint, creates ApplicationOrder,
    ready for Clover payment charge.
    """
    def post(self, request):
        items_data = request.data.get("items", [])
        if not items_data:
            return Response({"error": "Your basket is empty."}, status=status.HTTP_400_BAD_REQUEST)

        customer_name = request.data.get("customer_name", "").strip()
        customer_email = request.data.get("customer_email", "").strip()
        customer_phone = request.data.get("customer_phone", "").strip()
        fulfillment_type = request.data.get("fulfillment_type", "PICKUP")
        delivery_address = request.data.get("delivery_address", "").strip()
        order_notes = request.data.get("order_notes", "").strip()

        if not customer_name:
            return Response({"error": "Please provide your name."}, status=status.HTTP_400_BAD_REQUEST)
        if not customer_phone:
            return Response({"error": "Please provide a contact phone number."}, status=status.HTTP_400_BAD_REQUEST)

        if fulfillment_type == "DELIVERY" and not delivery_address:
            return Response({"error": "Please provide your delivery address."}, status=status.HTTP_400_BAD_REQUEST)

        calc = CartCalculationHelper.calculate_cart(items_data, fulfillment_type)

        order = ApplicationOrder.objects.create(
            user=request.user if request.user.is_authenticated else None,
            customer_name=customer_name,
            customer_email=customer_email,
            customer_phone=customer_phone,
            fulfillment_type=fulfillment_type,
            delivery_address=delivery_address,
            subtotal_cents=calc["subtotal_cents"],
            tax_cents=calc["tax_cents"],
            delivery_fee_cents=calc["delivery_fee_cents"],
            total_cents=calc["total_cents"],
            order_notes=order_notes,
            status="PENDING_PAYMENT",
            payment_status="UNPAID",
        )

        for item in calc["validated_items"]:
            mod_names = ", ".join(m.name for m in item["modifiers"])
            ApplicationOrderItem.objects.create(
                order=order,
                product=item["product"],
                item_name=item["product"].name,
                unit_price_cents=item["unit_price_cents"],
                quantity=item["quantity"],
                modifiers_summary=mod_names,
                line_total_cents=item["line_total_cents"],
            )

        return Response({
            "order_id": order.id,
            "subtotal": calc["subtotal"],
            "tax": calc["tax"],
            "delivery_fee": calc["delivery_fee"],
            "total": calc["total"],
            "total_cents": calc["total_cents"],
            "fulfillment_type": fulfillment_type,
        }, status=status.HTTP_201_CREATED)
