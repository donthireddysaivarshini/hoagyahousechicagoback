from typing import List, Dict, Any, Optional
from django.conf import settings
from catalog.models import Product, ModifierOption
from cart.models import Coupon
from cart.services.geo import GeoDistanceEngine


class PricingEngine:
    """
    Central server-side calculation engine for cart pricing, item modifiers,
    coupons, Chicago municipal food tax (10.25%), and 3.0-mile delivery boundary verification.
    """

    CHICAGO_TAX_RATE = getattr(settings, "CHICAGO_RESTAURANT_TAX_RATE", 0.1025)
    DELIVERY_FEE_CENTS = int(round(getattr(settings, "LOCAL_DELIVERY_FEE", 3.99) * 100))
    MINIMUM_DELIVERY_SUBTOTAL_CENTS = 1500  # $15.00 min order for delivery

    @classmethod
    def calculate(
        cls,
        items_data: List[Dict[str, Any]],
        fulfillment_type: str = "PICKUP",
        delivery_address: Optional[Any] = None,
        coupon_code: Optional[str] = None,
        tip_amount: float = 0.0,
    ) -> Dict[str, Any]:
        """
        Executes complete cart calculation and boundary validation.
        """
        fulfillment_type = str(fulfillment_type).upper().strip()
        if fulfillment_type not in ["PICKUP", "DELIVERY"]:
            fulfillment_type = "PICKUP"

        subtotal_cents = 0
        validated_items = []
        warnings = []

        # 1. Process items and modifiers
        for item in items_data:
            product_id = (
                item.get("productId")
                or item.get("product_id")
                or item.get("id")
            )
            quantity = int(item.get("quantity", 1))
            if quantity <= 0:
                continue

            product = None
            if str(product_id).isdigit():
                product = Product.objects.filter(id=int(product_id)).first()
            if product is None and product_id:
                product = Product.objects.filter(slug=str(product_id)).first()
            if product is None and item.get("name"):
                product = Product.objects.filter(name__iexact=str(item.get("name")).strip()).first()

            if product is None:
                warnings.append(f"Product ID {product_id} not found; omitted from calculation.")
                continue

            if not product.is_in_stock:
                warnings.append(f"'{product.name}' is currently 86'd / sold out; omitted.")
                continue

            # Extract selected modifier option IDs (flexible key naming)
            mod_ids = (
                item.get("selectedModifierOptionIds")
                or item.get("modifier_ids")
                or item.get("selectedModifiers")
                or []
            )
            clean_mod_ids = [int(m) for m in mod_ids if str(m).isdigit()]
            modifiers = list(ModifierOption.objects.filter(id__in=clean_mod_ids, is_available=True))

            # Fallback: match human-readable selectedOptions strings (e.g. "Bread: Toasted Garlic Brioche")
            if not modifiers and item.get("selectedOptions"):
                selected_opts_text = " ".join(str(x) for x in item.get("selectedOptions", [])).lower()
                for opt in ModifierOption.objects.filter(
                    modifier_group__products=product, is_available=True
                ).distinct():
                    if opt.name.lower() in selected_opts_text:
                        modifiers.append(opt)

            mod_extra_cents = sum(m.price_cents for m in modifiers)
            unit_price_cents = product.price_cents + mod_extra_cents
            line_total_cents = unit_price_cents * quantity
            subtotal_cents += line_total_cents

            validated_items.append({
                "productId": product.id,
                "name": product.name,
                "basePriceCents": product.price_cents,
                "unitPriceCents": unit_price_cents,
                "unitPrice": round(unit_price_cents / 100.0, 2),
                "quantity": quantity,
                "lineTotalCents": line_total_cents,
                "lineTotal": round(line_total_cents / 100.0, 2),
                "modifiers": [
                    {
                        "id": m.id,
                        "name": m.name,
                        "priceCents": m.price_cents,
                        "priceAdjustment": m.price_adjustment,
                    }
                    for m in modifiers
                ],
                "specialInstructions": item.get("specialInstructions", ""),
            })

        # 2. Coupon Validation & Discount
        discount_cents = 0
        coupon_obj: Optional[Coupon] = None
        coupon_message = ""

        if coupon_code:
            clean_code = str(coupon_code).strip().upper()
            try:
                coupon_obj = Coupon.objects.get(code=clean_code)
                is_valid, coupon_message = coupon_obj.validate_for_subtotal(subtotal_cents)
                if is_valid:
                    discount_cents = coupon_obj.calculate_discount_cents(subtotal_cents)
                else:
                    warnings.append(coupon_message)
            except Coupon.DoesNotExist:
                warnings.append(f"Coupon code '{clean_code}' is invalid.")

        subtotal_after_discount_cents = max(0, subtotal_cents - discount_cents)

        # 3. Chicago Food & Beverage Tax (10.25%)
        tax_cents = int(round(subtotal_after_discount_cents * cls.CHICAGO_TAX_RATE))

        # 4. Delivery Fee & 3-Mile Geo Boundary Enforcement
        delivery_fee_cents = 0
        distance_miles = 0.0
        delivery_eligible = True
        delivery_message = ""

        if fulfillment_type == "DELIVERY":
            delivery_fee_cents = cls.DELIVERY_FEE_CENTS
            delivery_eligible, distance_miles, delivery_message = GeoDistanceEngine.validate_delivery_radius(
                delivery_address or {}
            )
            if not delivery_eligible:
                warnings.append(delivery_message)

            # Minimum subtotal check for delivery
            if subtotal_cents < cls.MINIMUM_DELIVERY_SUBTOTAL_CENTS and subtotal_cents > 0:
                warnings.append(
                    f"Delivery orders require a minimum subtotal of ${cls.MINIMUM_DELIVERY_SUBTOTAL_CENTS / 100:.2f}."
                )

        # 5. Tips & Grand Total
        tip_cents = max(0, int(round(float(tip_amount or 0.0) * 100)))
        grand_total_cents = subtotal_after_discount_cents + tax_cents + delivery_fee_cents + tip_cents

        return {
            "valid": delivery_eligible and (len(validated_items) > 0 or len(items_data) == 0),
            "fulfillmentType": fulfillment_type,
            "deliveryDistanceMiles": distance_miles,
            "maxAllowedMiles": GeoDistanceEngine.MAX_DELIVERY_RADIUS_MILES,
            "deliveryEligible": delivery_eligible,
            "deliveryMessage": delivery_message,
            "summary": {
                "subtotalCents": subtotal_cents,
                "subtotal": round(subtotal_cents / 100.0, 2),
                "discountCents": discount_cents,
                "discountAmount": round(discount_cents / 100.0, 2),
                "couponCode": coupon_obj.code if (coupon_obj and discount_cents > 0) else None,
                "subtotalAfterDiscountCents": subtotal_after_discount_cents,
                "subtotalAfterDiscount": round(subtotal_after_discount_cents / 100.0, 2),
                "taxRate": cls.CHICAGO_TAX_RATE,
                "taxRatePercentage": round(cls.CHICAGO_TAX_RATE * 100, 2),
                "taxCents": tax_cents,
                "taxAmount": round(tax_cents / 100.0, 2),
                "deliveryFeeCents": delivery_fee_cents,
                "deliveryFee": round(delivery_fee_cents / 100.0, 2),
                "tipCents": tip_cents,
                "tipAmount": round(tip_cents / 100.0, 2),
                "grandTotalCents": grand_total_cents,
                "grandTotal": round(grand_total_cents / 100.0, 2),
                "suggestedTips": [2.00, 3.00, 5.00],
            },
            "items": validated_items,
            "itemCount": sum(i["quantity"] for i in validated_items),
            "warnings": warnings,
        }
