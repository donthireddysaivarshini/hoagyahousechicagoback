from typing import List, Dict, Any, Optional
from django.conf import settings
from catalog.models import Product, ProductVariant, ModifierOption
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
        user: Optional[Any] = None,
        reward_redemptions: Optional[List[Dict[str, Any]]] = None,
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
        validation_errors = []

        # 1. Process items, size variants, and modifiers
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
                msg = f"'{product.name}' is currently 86'd / sold out."
                warnings.append(msg)
                validation_errors.append(msg)
                continue

            # Resolve optional Size / Piece Variant
            variant_id = item.get("variantId") or item.get("variant_id")
            variant_obj = None
            base_price_cents = product.price_cents
            variant_name = ""

            if variant_id is not None:
                variant_obj = ProductVariant.objects.filter(id=variant_id, product=product).first()
                if variant_obj is None:
                    msg = f"Invalid size/variant selected for '{product.name}'."
                    warnings.append(msg)
                    validation_errors.append(msg)
                    continue
                if not variant_obj.is_available:
                    msg = f"Size '{variant_obj.name}' for '{product.name}' is currently unavailable."
                    warnings.append(msg)
                    validation_errors.append(msg)
                    continue
                base_price_cents = variant_obj.price_cents
                variant_name = variant_obj.name
            elif product.variants.exists():
                default_v = product.variants.filter(is_default=True, is_available=True).first() or product.variants.filter(is_available=True).first()
                if default_v:
                    variant_obj = default_v
                    base_price_cents = default_v.price_cents
                    variant_name = default_v.name

            # Extract selected modifier option IDs (flexible key naming)
            mod_ids = (
                item.get("selectedModifierOptionIds")
                or item.get("modifier_ids")
                or item.get("selectedModifiers")
                or []
            )
            clean_mod_ids = [int(m) for m in mod_ids if str(m).isdigit()]

            # Detect explicitly requested unavailable modifier options
            if clean_mod_ids:
                requested_mods = list(ModifierOption.objects.select_related("modifier_group").filter(id__in=clean_mod_ids))
                unavailable = [m for m in requested_mods if not m.is_available]
                if unavailable:
                    bad_names = ", ".join(m.name for m in unavailable)
                    msg = f"Selected option(s) are currently unavailable: {bad_names}."
                    warnings.append(msg)
                    validation_errors.append(msg)
                modifiers = [m for m in requested_mods if m.is_available]
            else:
                modifiers = []

            # Enforce modifier group min/max rules when caller requests strict validation
            # or passes explicit modifierSelections
            if item.get("validateModifiers") or "selectedModifierOptionIds" in item:
                settings_map = {
                    s.modifier_group_id: s for s in product.modifier_settings.all()
                }
                for grp in product.modifier_groups.all():
                    setting = settings_map.get(grp.id)
                    req = setting.override_is_required if (setting and setting.override_is_required is not None) else grp.is_required
                    min_req = setting.override_min_required if (setting and setting.override_min_required is not None) else grp.min_required
                    max_all = setting.override_max_allowed if (setting and setting.override_max_allowed is not None) else grp.max_allowed
                    chosen_in_grp = [m for m in modifiers if m.modifier_group_id == grp.id]
                    effective_min = max(1, min_req) if req else min_req
                    if effective_min and len(chosen_in_grp) < effective_min:
                        validation_errors.append(f"Please select at least {effective_min} option for '{grp.name}' on '{product.name}'.")
                    if max_all and len(chosen_in_grp) > max_all:
                        validation_errors.append(f"You may select at most {max_all} option(s) for '{grp.name}' on '{product.name}'.")

            # Fallback: match human-readable selectedOptions strings (e.g. "Bread: Toasted Garlic Brioche")
            if not modifiers and not clean_mod_ids and item.get("selectedOptions"):
                selected_opts_text = " ".join(str(x) for x in item.get("selectedOptions", [])).lower()
                for opt in ModifierOption.objects.select_related("modifier_group").filter(
                    modifier_group__products=product, is_available=True
                ).distinct():
                    if opt.name.lower() in selected_opts_text:
                        modifiers.append(opt)

            mod_extra_cents = sum(m.price_cents for m in modifiers)
            unit_price_cents = base_price_cents + mod_extra_cents
            line_total_cents = unit_price_cents * quantity
            subtotal_cents += line_total_cents

            validated_items.append({
                "productId": product.id,
                "name": product.name,
                "imageUrl": product.image.url if product.image else (product.img or ""),
                "variantId": variant_obj.id if variant_obj else None,
                "variantName": variant_name,
                "basePriceCents": base_price_cents,
                "unitPriceCents": unit_price_cents,
                "unitPrice": round(unit_price_cents / 100.0, 2),
                "quantity": quantity,
                "lineTotalCents": line_total_cents,
                "lineTotal": round(line_total_cents / 100.0, 2),
                "modifiers": [
                    {
                        "id": m.id,
                        "groupName": m.modifier_group.name if m.modifier_group else "",
                        "name": m.name,
                        "priceCents": m.price_cents,
                        "priceAdjustment": m.price_adjustment,
                    }
                    for m in modifiers
                ],
                "specialInstructions": item.get("specialInstructions", ""),
                "isLoyaltyReward": False,
                "loyaltyRewardId": None,
                "pointsRedeemed": 0,
            })

        # 1B. Process Optional Loyalty Reward Redemptions (Base/Variant Free, Paid Extras Normal)
        from loyalty.services import LoyaltyError, LoyaltyService
        loyalty_cfg = LoyaltyService.get_settings()
        total_points_redeemed = 0
        reward_objects_used = []

        if reward_redemptions:
            try:
                resolved_rewards, total_points_redeemed = LoyaltyService.validate_redemptions_for_user(
                    user=user,
                    reward_requests=reward_redemptions,
                    has_paid_items=len(validated_items) > 0,
                    settings_obj=loyalty_cfg,
                )
                for reward, clean_mod_ids in resolved_rewards:
                    product = reward.product
                    variant_obj = reward.variant
                    if variant_obj is None and product.variants.exists():
                        variant_obj = (
                            product.variants.filter(is_default=True, is_available=True).first()
                            or product.variants.filter(is_available=True).first()
                        )
                    variant_name = variant_obj.name if variant_obj else ""

                    if clean_mod_ids:
                        requested_mods = list(
                            ModifierOption.objects.select_related("modifier_group").filter(id__in=clean_mod_ids)
                        )
                        unavailable = [m for m in requested_mods if not m.is_available]
                        if unavailable:
                            bad_names = ", ".join(m.name for m in unavailable)
                            msg = f"Selected reward option(s) are currently unavailable: {bad_names}."
                            warnings.append(msg)
                            validation_errors.append(msg)
                        modifiers = [m for m in requested_mods if m.is_available]
                    else:
                        modifiers = []

                    # Enforce paid extras unless admin configured free_reward_includes_paid_modifiers=True
                    mod_extra_cents = (
                        0
                        if loyalty_cfg.free_reward_includes_paid_modifiers
                        else sum(m.price_cents for m in modifiers)
                    )
                    subtotal_cents += mod_extra_cents
                    reward_objects_used.append(reward)

                    validated_items.append({
                        "productId": product.id,
                        "name": f"{reward.name} ({product.name})" if reward.name.lower() != product.name.lower() else reward.name,
                        "imageUrl": (
                            reward.custom_image.url
                            if reward.custom_image
                            else (product.image.url if product.image else (product.img or ""))
                        ),
                        "variantId": variant_obj.id if variant_obj else None,
                        "variantName": variant_name,
                        "basePriceCents": 0,
                        "unitPriceCents": mod_extra_cents,
                        "unitPrice": round(mod_extra_cents / 100.0, 2),
                        "quantity": 1,
                        "lineTotalCents": mod_extra_cents,
                        "lineTotal": round(mod_extra_cents / 100.0, 2),
                        "modifiers": [
                            {
                                "id": m.id,
                                "groupName": m.modifier_group.name if m.modifier_group else "",
                                "name": m.name,
                                "priceCents": 0 if loyalty_cfg.free_reward_includes_paid_modifiers else m.price_cents,
                                "priceAdjustment": 0.0 if loyalty_cfg.free_reward_includes_paid_modifiers else m.price_adjustment,
                            }
                            for m in modifiers
                        ],
                        "specialInstructions": "",
                        "isLoyaltyReward": True,
                        "loyaltyRewardId": reward.id,
                        "pointsRedeemed": reward.points_required,
                    })
            except LoyaltyError as exc:
                err_msg = str(exc.message if hasattr(exc, "message") else exc)
                warnings.append(err_msg)
                validation_errors.append(err_msg)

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

        # 3. Dynamic Municipal Food Tax & Delivery Settings from SiteSettings (Admin)
        from content.models import SiteSettings
        pricing_cfg = SiteSettings.get_pricing_config()
        tax_rate = pricing_cfg["tax_rate"]
        tax_cents = int(round(subtotal_after_discount_cents * tax_rate))

        # 4. Delivery Fee & Geo Boundary Enforcement
        delivery_fee_cents = 0
        distance_miles = 0.0
        delivery_eligible = True
        delivery_message = ""
        distance_method = ""
        matched_address = ""
        delivery_lat = None
        delivery_lon = None
        max_radius_miles = pricing_cfg["delivery_radius_miles"]
        min_delivery_cents = pricing_cfg["min_delivery_subtotal_cents"]

        if fulfillment_type == "DELIVERY":
            delivery_fee_cents = pricing_cfg["delivery_fee_cents"]
            geo_eval = GeoDistanceEngine.evaluate_delivery_address(
                delivery_address or {}, max_miles=max_radius_miles
            )
            delivery_eligible = geo_eval["eligible"]
            distance_miles = geo_eval["distance_miles"]
            delivery_message = geo_eval["message"]
            distance_method = geo_eval["method"]
            matched_address = geo_eval["matched_address"]
            delivery_lat = geo_eval.get("latitude")
            delivery_lon = geo_eval.get("longitude")
            if not delivery_eligible:
                warnings.append(delivery_message)

            # Minimum subtotal check for delivery
            has_any_items = len(validated_items) > 0
            if has_any_items and subtotal_cents < min_delivery_cents:
                warnings.append(
                    f"Delivery orders require a minimum subtotal of ${min_delivery_cents / 100:.2f}."
                )

        # 5. Tips & Grand Total
        tip_cents = max(0, int(round(float(tip_amount or 0.0) * 100)))
        grand_total_cents = subtotal_after_discount_cents + tax_cents + delivery_fee_cents + tip_cents

        # 6. Server-side Loyalty Points Preview
        is_auth = bool(user and getattr(user, "is_authenticated", False))
        if not loyalty_cfg.earn_points_on_reward_orders and total_points_redeemed > 0:
            loyalty_eligible_cents = 0
        elif loyalty_cfg.eligible_spend_basis == "SUBTOTAL_BEFORE_DISCOUNT":
            loyalty_eligible_cents = subtotal_cents
        elif loyalty_cfg.eligible_spend_basis == "GRAND_TOTAL":
            loyalty_eligible_cents = grand_total_cents
        else:
            loyalty_eligible_cents = subtotal_after_discount_cents

        points_to_earn = LoyaltyService.calculate_points_for_spend(loyalty_eligible_cents, loyalty_cfg)
        current_balance = (
            LoyaltyService.get_or_create_account(user, lock=False).current_balance
            if is_auth
            else 0
        )

        return {
            "valid": (
                delivery_eligible
                and len(validation_errors) == 0
                and (len(validated_items) > 0 or (len(items_data) == 0 and not reward_redemptions))
            ),
            "validationErrors": validation_errors,
            "fulfillmentType": fulfillment_type,
            "deliveryDistanceMiles": distance_miles,
            "deliveryLatitude": delivery_lat,
            "deliveryLongitude": delivery_lon,
            "distanceMethod": distance_method,
            "matchedAddress": matched_address,
            "maxAllowedMiles": max_radius_miles,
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
                "taxRate": tax_rate,
                "taxRatePercentage": pricing_cfg["tax_rate_percent"],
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
            "loyalty": {
                "isEnabled": loyalty_cfg.is_enabled,
                "isAuthenticated": is_auth,
                "pointsPerDollar": loyalty_cfg.points_per_dollar,
                "eligibleSpendCents": loyalty_eligible_cents,
                "pointsToEarn": points_to_earn if is_auth else 0,
                "potentialGuestPoints": points_to_earn,
                "pointsRedeemed": total_points_redeemed,
                "currentBalance": current_balance,
                "balanceAfterOrder": max(0, current_balance - total_points_redeemed + (points_to_earn if is_auth else 0)),
            },
            "rewardObjects": reward_objects_used,
            "items": validated_items,
            "itemCount": sum(i["quantity"] for i in validated_items),
            "warnings": warnings,
        }
