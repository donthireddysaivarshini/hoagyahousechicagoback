from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny
from django.conf import settings
from django.db import transaction
from django.db.models import F
from cart.models import Coupon, Cart, CartItem
from catalog.models import Product, ProductVariant, ModifierOption
from cart.services.geo import GeoDistanceEngine
from cart.services.pricing import PricingEngine
from loyalty.services import LoyaltyError, LoyaltyService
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
        reward_redemptions = data.get("rewardRedemptions") or data.get("reward_redemptions") or []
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
            user=request.user,
            reward_redemptions=reward_redemptions,
        )
        calc.pop("rewardObjects", None)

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


class DeliveryAddressCheckView(APIView):
    """
    Checks whether a street address / ZIP falls within the 3.0-mile driving radius
    from 7116 S Yates Blvd, Chicago, IL 60649.
    """
    permission_classes = [AllowAny]

    def post(self, request):
        address = request.data.get("deliveryAddress") or request.data.get("delivery_address") or request.data
        if isinstance(address, str):
            address = {"street": address}
        from content.models import SiteSettings
        max_miles = SiteSettings.get_pricing_config()["delivery_radius_miles"]
        res = GeoDistanceEngine.evaluate_delivery_address(address, max_miles=max_miles)
        return Response({
            "valid": res["eligible"],
            "deliveryEligible": res["eligible"],
            "distanceMiles": res["distance_miles"],
            "latitude": res.get("latitude"),
            "longitude": res.get("longitude"),
            "maxAllowedMiles": max_miles,
            "distanceMethod": res["method"],
            "matchedAddress": res["matched_address"],
            "message": res["message"],
        }, status=status.HTTP_200_OK)


class ReverseGeocodeView(APIView):
    """
    Reverse-geocodes pinned map coordinates (lat/lng) via OpenStreetMap Nominatim
    and returns delivery radius eligibility from 7116 S Yates Blvd.
    """
    permission_classes = [AllowAny]

    def post(self, request):
        raw_lat = request.data.get("latitude") or request.data.get("lat")
        raw_lon = request.data.get("longitude") or request.data.get("lng") or request.data.get("lon")
        try:
            lat = float(raw_lat)
            lon = float(raw_lon)
        except (TypeError, ValueError):
            return Response({"error": "Valid latitude and longitude are required."}, status=status.HTTP_400_BAD_REQUEST)

        from content.models import SiteSettings
        max_miles = SiteSettings.get_pricing_config()["delivery_radius_miles"]
        res = GeoDistanceEngine.reverse_geocode_coordinates(lat, lon)
        return Response({
            "valid": res["eligible"],
            "deliveryEligible": res["eligible"],
            "distanceMiles": res["distance_miles"],
            "maxAllowedMiles": max_miles,
            "latitude": res.get("latitude"),
            "longitude": res.get("longitude"),
            "street": res.get("street", ""),
            "city": res.get("city", ""),
            "state": res.get("state", ""),
            "zipCode": res.get("zipCode", ""),
            "matchedAddress": res.get("matched_address", ""),
            "message": res["message"],
        }, status=status.HTTP_200_OK)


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
        reward_redemptions = data.get("rewardRedemptions") or data.get("reward_redemptions") or []
        if not items_data and not reward_redemptions:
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

        # Normalize & validate 10-digit US (+1) phone number matching Chicago store format
        digits_only = "".join(ch for ch in customer_phone if ch.isdigit())
        if len(digits_only) == 11 and digits_only.startswith("1"):
            digits_only = digits_only[1:]
        if len(digits_only) != 10:
            return Response(
                {"error": "Please enter a valid 10-digit US phone number (+1 XXX-XXX-XXXX)."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        customer_phone = f"+1 ({digits_only[:3]}) {digits_only[3:6]}-{digits_only[6:]}"

        # Calculate and validate cart + optional loyalty redemptions
        calc = PricingEngine.calculate(
            items_data=items_data,
            fulfillment_type=fulfillment_type,
            delivery_address=delivery_address,
            coupon_code=coupon_code,
            tip_amount=tip_amount,
            user=request.user,
            reward_redemptions=reward_redemptions,
        )
        reward_objects = calc.pop("rewardObjects", [])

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

        if cents["grandTotalCents"] == 0 and calc["fulfillmentType"] != "PICKUP":
            return Response(
                {"error": "Delivery orders require paid items or a delivery fee."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        applied_coupon_code = summary.get("couponCode") or ""
        try:
            with transaction.atomic():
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
                    coupon_code_snapshot=applied_coupon_code,
                    tip_cents=cents["tipCents"],
                    total_cents=cents["grandTotalCents"],
                    order_notes=order_notes,
                    status="RECEIVED",
                    payment_status="UNPAID",
                )
                if applied_coupon_code and cents["discountCents"] > 0:
                    Coupon.objects.filter(code=applied_coupon_code).update(times_used=F("times_used") + 1)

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
                        product_img=item.get("imageUrl", ""),
                        is_loyalty_reward=bool(item.get("isLoyaltyReward")),
                        loyalty_reward_id=item.get("loyaltyRewardId"),
                        points_redeemed=int(item.get("pointsRedeemed") or 0),
                    )
                    for mod in item["modifiers"]:
                        ApplicationOrderItemModifier.objects.create(
                            order_item=order_item,
                            modifier_option_id=mod["id"],
                            group_name_snapshot=mod.get("groupName", ""),
                            option_name_snapshot=mod["name"],
                            price_cents_snapshot=mod["priceCents"],
                        )

                if reward_objects:
                    LoyaltyService.deduct_redemptions_for_order(
                        order=order,
                        user=request.user,
                        rewards=reward_objects,
                    )

                requires_payment = cents["grandTotalCents"] > 0
                if not requires_payment and order.fulfillment_type == "PICKUP":
                    order.mark_confirmed()
                    order.refresh_from_db()
        except LoyaltyError as exc:
            err_msg = str(exc.message if hasattr(exc, "message") else exc)
            return Response({"error": err_msg}, status=status.HTTP_400_BAD_REQUEST)

        from orders.serializers import OrderDetailSerializer
        return Response({
            "orderId": order.id,
            "orderNumber": order.order_number,
            "fulfillmentType": order.fulfillment_type,
            "deliveryDistanceMiles": float(order.delivery_distance_miles),
            "summary": calc["summary"],
            "loyalty": calc.get("loyalty"),
            "cents": cents,
            "requiresPayment": requires_payment,
            "status": order.status,
            "paymentStatus": order.payment_status,
            "order": OrderDetailSerializer(order).data if not requires_payment else None,
        }, status=status.HTTP_201_CREATED)


class CartSyncView(APIView):
    """
    Persistent cart API preserving distinct customized cart items
    (distinct combinations of product + variant + modifier set stay separate).
    Supports authenticated users or session-key guests.
    """
    permission_classes = [AllowAny]

    def _get_or_create_cart(self, request):
        if request.user.is_authenticated:
            cart, _ = Cart.objects.get_or_create(user=request.user)
            return cart
        if not request.session.session_key:
            request.session.create()
        cart, _ = Cart.objects.get_or_create(session_key=request.session.session_key, user=None)
        return cart

    def _serialize_cart(self, cart):
        items_out = []
        for ci in cart.items.select_related("product", "variant").prefetch_related("selected_modifiers").all():
            mod_ids = sorted(m.id for m in ci.selected_modifiers.all())
            key = f"{ci.product.slug or ci.product.id}::v={ci.variant_id or 0}::m={','.join(str(x) for x in mod_ids)}"
            items_out.append({
                "id": ci.product.slug or str(ci.product.id),
                "cartKey": key,
                "productId": ci.product.id,
                "slug": ci.product.slug,
                "variantId": ci.variant_id,
                "variantName": ci.variant.name if ci.variant else None,
                "name": f"{ci.product.name} ({ci.variant.name})" if ci.variant else ci.product.name,
                "numericPrice": ci.unit_price,
                "price": f"${ci.unit_price:.2f}",
                "quantity": ci.quantity,
                "modifierIds": mod_ids,
                "selectedOptions": [m.name for m in ci.selected_modifiers.all()],
                "lineTotalCents": ci.line_total_cents,
            })
        return {
            "cartId": cart.id,
            "itemCount": sum(i["quantity"] for i in items_out),
            "subtotalCents": cart.subtotal_cents,
            "subtotal": cart.subtotal,
            "items": items_out,
        }

    def get(self, request):
        cart = self._get_or_create_cart(request)
        return Response(self._serialize_cart(cart), status=status.HTTP_200_OK)

    def post(self, request):
        cart = self._get_or_create_cart(request)
        product_lookup = request.data.get("productId") or request.data.get("product_id")
        quantity = int(request.data.get("quantity", 1))
        variant_id = request.data.get("variantId") or request.data.get("variant_id")
        mod_ids = sorted(int(m) for m in (request.data.get("modifierIds") or request.data.get("modifier_ids") or []) if str(m).isdigit())

        product = None
        if str(product_lookup).isdigit():
            product = Product.objects.filter(id=int(product_lookup), is_in_stock=True).first()
        elif product_lookup:
            product = Product.objects.filter(slug=str(product_lookup), is_in_stock=True).first()

        if not product:
            return Response({"error": "Product not found or out of stock."}, status=status.HTTP_404_NOT_FOUND)

        variant = ProductVariant.objects.filter(id=variant_id, product=product).first() if variant_id else None

        # Match existing line ONLY when product + variant + exact sorted modifier ID set match
        matched_line = None
        for ci in cart.items.filter(product=product, variant=variant).prefetch_related("selected_modifiers"):
            existing_mods = sorted(ci.selected_modifiers.values_list("id", flat=True))
            if existing_mods == mod_ids:
                matched_line = ci
                break

        if matched_line:
            matched_line.quantity += max(1, quantity)
            matched_line.save(update_fields=["quantity"])
        else:
            line = CartItem.objects.create(cart=cart, product=product, variant=variant, quantity=max(1, quantity))
            if mod_ids:
                line.selected_modifiers.set(ModifierOption.objects.filter(id__in=mod_ids, is_available=True))

        return Response(self._serialize_cart(cart), status=status.HTTP_200_OK)

    def delete(self, request):
        cart = self._get_or_create_cart(request)
        cart.items.all().delete()
        return Response(self._serialize_cart(cart), status=status.HTTP_200_OK)
