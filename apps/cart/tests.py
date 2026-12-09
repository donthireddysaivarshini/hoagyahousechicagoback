from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework import status
from catalog.models import Category, Product, ModifierGroup, ModifierOption
from cart.models import Coupon
from cart.services.geo import GeoDistanceEngine, STORE_LATITUDE, STORE_LONGITUDE
from cart.services.pricing import PricingEngine


class GeoDistanceEngineTests(TestCase):
    def test_same_location_distance_is_zero(self):
        distance = GeoDistanceEngine.haversine_distance_miles(
            STORE_LATITUDE, STORE_LONGITUDE, STORE_LATITUDE, STORE_LONGITUDE
        )
        self.assertEqual(distance, 0.0)

    def test_south_shore_within_boundary(self):
        # 7300 S Shore Dr (~0.2 miles from store)
        lat, lon = 41.7628, -87.5684
        distance = GeoDistanceEngine.haversine_distance_miles(lat, lon)
        self.assertLessEqual(distance, 3.0)

        is_valid, dist, msg = GeoDistanceEngine.validate_delivery_radius(
            {"latitude": lat, "longitude": lon, "zipCode": "60649"}
        )
        self.assertTrue(is_valid)
        self.assertLessEqual(dist, 3.0)

    def test_hyde_park_edge_within_boundary(self):
        # Hyde Park South (~2.3 miles away)
        lat, lon = 41.7850, -87.5950
        is_valid, dist, msg = GeoDistanceEngine.validate_delivery_radius(
            {"latitude": lat, "longitude": lon, "zipCode": "60637"}
        )
        self.assertTrue(is_valid)
        self.assertLessEqual(dist, 3.0)

    def test_downtown_chicago_outside_boundary(self):
        # The Loop (~8.5 miles away)
        lat, lon = 41.8820, -87.6278
        is_valid, dist, msg = GeoDistanceEngine.validate_delivery_radius(
            {"latitude": lat, "longitude": lon, "zipCode": "60601"}
        )
        self.assertFalse(is_valid)
        self.assertGreater(dist, 3.0)
        self.assertIn("Hoagy House delivery is strictly limited to 3.0 miles", msg)


class PricingEngineTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Sandwiches", slug="sandwiches")
        self.product = Product.objects.create(
            category=self.category,
            name="Hoagy Philly Steak",
            price_cents=1000,  # $10.00 for clean math
            is_in_stock=True
        )
        self.mod_group = ModifierGroup.objects.create(name="Extras", selection_type="MULTI")
        self.mod_option = ModifierOption.objects.create(
            modifier_group=self.mod_group,
            name="Extra Cheese",
            price_cents=100  # +$1.00
        )
        self.coupon_pct = Coupon.objects.create(
            code="TEST10",
            discount_type="PERCENTAGE",
            discount_value=10.0,
            min_order_subtotal_cents=0,
            is_active=True
        )
        self.coupon_fixed = Coupon.objects.create(
            code="SAVE5",
            discount_type="FIXED_AMOUNT",
            discount_value=5.0,
            min_order_subtotal_cents=2000,  # $20.00 min
            is_active=True
        )

    def test_pricing_calculation_with_modifiers_and_tax(self):
        # 1x Product ($10.00) + Extra Cheese ($1.00) = $11.00 subtotal
        # Tax = $11.00 * 10.25% = $1.13
        # Delivery = $0.00 for PICKUP
        items = [{
            "productId": self.product.id,
            "quantity": 1,
            "selectedModifierOptionIds": [self.mod_option.id]
        }]
        result = PricingEngine.calculate(items_data=items, fulfillment_type="PICKUP")

        self.assertEqual(result["summary"]["subtotalCents"], 1100)
        self.assertEqual(result["summary"]["subtotal"], 11.00)
        self.assertEqual(result["summary"]["taxCents"], 113)  # 1100 * 0.1025 = 112.75 -> 113
        self.assertEqual(result["summary"]["deliveryFeeCents"], 0)
        self.assertEqual(result["summary"]["grandTotalCents"], 1213)  # 1100 + 113 = 1213 ($12.13)

    def test_percentage_coupon_discount(self):
        items = [{
            "productId": self.product.id,
            "quantity": 2,  # 2x $10.00 = $20.00
            "selectedModifierOptionIds": []
        }]
        # 10% off $20.00 = $2.00 discount. Subtotal after discount = $18.00
        # Tax on $18.00 = $18.00 * 10.25% = $1.85 ($1.845 rounded to 185 cents)
        result = PricingEngine.calculate(
            items_data=items,
            fulfillment_type="PICKUP",
            coupon_code="TEST10"
        )
        self.assertEqual(result["summary"]["subtotalCents"], 2000)
        self.assertEqual(result["summary"]["discountCents"], 200)
        self.assertEqual(result["summary"]["subtotalAfterDiscountCents"], 1800)
        self.assertEqual(result["summary"]["taxCents"], 184)

    def test_coupon_min_spend_rejection(self):
        # 1x $10.00 item when SAVE5 requires $20.00 min
        items = [{"productId": self.product.id, "quantity": 1}]
        result = PricingEngine.calculate(
            items_data=items,
            fulfillment_type="PICKUP",
            coupon_code="SAVE5"
        )
        self.assertEqual(result["summary"]["discountCents"], 0)
        self.assertTrue(any("requires a minimum order subtotal" in w for w in result["warnings"]))


class CartAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.category = Category.objects.create(name="Sandwiches", slug="sandwiches")
        self.product = Product.objects.create(
            category=self.category,
            name="Famous Chicago Sweet Steak",
            price_cents=1199,
            is_in_stock=True
        )
        self.coupon = Coupon.objects.create(
            code="WELCOME10",
            discount_type="PERCENTAGE",
            discount_value=10.0,
            min_order_subtotal_cents=0,
            is_active=True
        )

    def test_cart_calculate_pickup_endpoint(self):
        url = reverse("cart-calculate")
        payload = {
            "fulfillmentType": "PICKUP",
            "items": [{"productId": self.product.id, "quantity": 1}]
        }
        response = self.client.post(url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["valid"])
        self.assertEqual(response.data["summary"]["subtotal"], 11.99)
        self.assertEqual(response.data["summary"]["deliveryFee"], 0.0)

    def test_cart_calculate_delivery_within_zone(self):
        url = reverse("cart-calculate")
        payload = {
            "fulfillmentType": "DELIVERY",
            "deliveryAddress": {
                "street": "7300 S Shore Dr",
                "city": "Chicago",
                "state": "IL",
                "zipCode": "60649",
                "latitude": 41.7628,
                "longitude": -87.5684
            },
            "items": [{"productId": self.product.id, "quantity": 2}]
        }
        response = self.client.post(url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["valid"])
        self.assertTrue(response.data["deliveryEligible"])
        self.assertEqual(response.data["summary"]["deliveryFee"], 3.99)
        self.assertLessEqual(response.data["deliveryDistanceMiles"], 3.0)

    def test_cart_calculate_delivery_out_of_zone_returns_400(self):
        url = reverse("cart-calculate")
        payload = {
            "fulfillmentType": "DELIVERY",
            "deliveryAddress": {
                "street": "100 N State St",
                "city": "Chicago",
                "state": "IL",
                "zipCode": "60602",
                "latitude": 41.8840,
                "longitude": -87.6280
            },
            "items": [{"productId": self.product.id, "quantity": 2}]
        }
        response = self.client.post(url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["valid"])
        self.assertEqual(response.data["errorCode"], "OUT_OF_DELIVERY_ZONE")
        self.assertGreater(response.data["calculatedDistanceMiles"], 3.0)

    def test_validate_coupon_api(self):
        url = reverse("validate-coupon")
        # Valid coupon test
        res = self.client.post(url, {"code": "WELCOME10", "subtotal": 30.00}, format="json")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertTrue(res.data["valid"])
        self.assertEqual(res.data["discountAmount"], 3.00)

        # Non-existent coupon test
        res_invalid = self.client.post(url, {"code": "FAKESTEAK99", "subtotal": 30.00}, format="json")
        self.assertEqual(res_invalid.status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(res_invalid.data["valid"])

    def test_slug_lookup_and_modifier_string_matching(self):
        from catalog.models import ModifierGroup, ModifierOption
        group = ModifierGroup.objects.create(name="Choice of Bread", selection_type="SINGLE")
        group.products.add(self.product)
        ModifierOption.objects.create(
            modifier_group=group,
            name="Toasted Garlic Brioche",
            price_cents=75,
            is_available=True,
        )
        res = self.client.post("/api/cart/calculate/", {
            "items": [{
                "productId": self.product.slug,
                "quantity": 1,
                "selectedOptions": ["Bread: Toasted Garlic Brioche"],
            }],
            "fulfillmentType": "PICKUP",
        }, format="json")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["summary"]["subtotalCents"], self.product.price_cents + 75)

    def test_variant_pricing_required_min_max_and_unavailable_modifier(self):
        from catalog.models import ProductVariant, ModifierGroup, ModifierOption, ProductModifierSetting
        v_12 = ProductVariant.objects.create(product=self.product, name="12 Inch", price_cents=1499)
        grp = ModifierGroup.objects.create(
            name="Protein",
            selection_type="SINGLE",
            is_required=True,
            min_required=1,
            max_allowed=1,
        )
        opt_ok = ModifierOption.objects.create(modifier_group=grp, name="Grilled Chicken", price_cents=0, is_available=True)
        opt_86 = ModifierOption.objects.create(modifier_group=grp, name="Sold Out Beef", price_cents=100, is_available=False)
        ProductModifierSetting.objects.create(product=self.product, modifier_group=grp)

        # Missing required modifier rejected when validateModifiers=True
        res_missing = self.client.post("/api/cart/calculate/", {
            "items": [{"productId": self.product.id, "variantId": v_12.id, "quantity": 1, "validateModifiers": True}],
            "fulfillmentType": "PICKUP",
        }, format="json")
        self.assertEqual(res_missing.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(res_missing.data["errorCode"], "INVALID_MODIFIER_OR_ITEM")

        # Unavailable modifier rejected cleanly
        res_86 = self.client.post("/api/cart/calculate/", {
            "items": [{"productId": self.product.id, "variantId": v_12.id, "modifier_ids": [opt_86.id], "quantity": 1}],
            "fulfillmentType": "PICKUP",
        }, format="json")
        self.assertEqual(res_86.status_code, status.HTTP_400_BAD_REQUEST)

        # Valid 12-inch variant + available required modifier charges exact $14.99
        res_ok = self.client.post("/api/cart/calculate/", {
            "items": [{
                "productId": self.product.id,
                "variantId": v_12.id,
                "selectedModifierOptionIds": [opt_ok.id],
                "quantity": 1,
            }],
            "fulfillmentType": "PICKUP",
        }, format="json")
        self.assertEqual(res_ok.status_code, status.HTTP_200_OK)
        self.assertEqual(res_ok.data["summary"]["subtotalCents"], 1499)

    def test_persistent_cart_keeps_distinct_customized_lines_separate(self):
        from catalog.models import ModifierGroup, ModifierOption
        grp = ModifierGroup.objects.create(name="Bread Test", selection_type="SINGLE")
        m1 = ModifierOption.objects.create(modifier_group=grp, name="French Roll", price_cents=0)
        m2 = ModifierOption.objects.create(modifier_group=grp, name="Brioche Roll", price_cents=75)

        r1 = self.client.post("/api/cart/items/", {
            "productId": self.product.id,
            "modifierIds": [m1.id],
            "quantity": 1,
        }, format="json")
        self.assertEqual(r1.status_code, status.HTTP_200_OK)
        self.assertEqual(len(r1.data["items"]), 1)

        r2 = self.client.post("/api/cart/items/", {
            "productId": self.product.id,
            "modifierIds": [m2.id],
            "quantity": 2,
        }, format="json")
        self.assertEqual(r2.status_code, status.HTTP_200_OK)
        # Distinct modifier selections must remain 2 separate cart lines!
        self.assertEqual(len(r2.data["items"]), 2)
        self.assertEqual(r2.data["itemCount"], 3)

    def test_foreign_or_empty_zip_rejected_for_delivery(self):
        res_hyderabad = self.client.post("/api/cart/calculate/", {
            "fulfillmentType": "DELIVERY",
            "deliveryAddress": {"street": "Road No 3, Jagadgirigutta, Hyderabad", "zipCode": "500037"},
            "items": [{"productId": self.product.id, "quantity": 2}],
        }, format="json")
        self.assertEqual(res_hyderabad.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(res_hyderabad.data["errorCode"], "OUT_OF_DELIVERY_ZONE")
        self.assertIn("500037", res_hyderabad.data["message"])

        res_empty = self.client.post("/api/cart/calculate/", {
            "fulfillmentType": "DELIVERY",
            "deliveryAddress": {"street": "Unknown", "zipCode": ""},
            "items": [{"productId": self.product.id, "quantity": 2}],
        }, format="json")
        self.assertEqual(res_empty.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(res_empty.data["errorCode"], "OUT_OF_DELIVERY_ZONE")

    def test_stale_jwt_does_not_break_public_endpoints_but_protects_private(self):
        self.client.credentials(HTTP_AUTHORIZATION="Bearer invalid.stale.token")
        # Public endpoints must still work smoothly even when browser holds an expired JWT
        res_cfg = self.client.get("/api/payments/config/")
        self.assertEqual(res_cfg.status_code, status.HTTP_200_OK)
        res_calc = self.client.post("/api/cart/calculate/", {
            "fulfillmentType": "PICKUP",
            "items": [{"productId": self.product.id, "quantity": 1}],
        }, format="json")
        self.assertEqual(res_calc.status_code, status.HTTP_200_OK)
        res_coupon = self.client.post("/api/cart/validate-coupon/", {"code": "WELCOME10", "subtotal": 20}, format="json")
        self.assertEqual(res_coupon.status_code, status.HTTP_200_OK)
        # Protected endpoints must STILL return 401
        res_priv = self.client.get("/api/auth/addresses/")
        self.assertEqual(res_priv.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_osrm_driving_distance_boundary_enforcement(self):
        from unittest.mock import patch
        from django.test import override_settings

        # Simulate US Census matching a Hyde Park point (~2.1 mi straight line, 3.45 mi driving)
        with override_settings(ENABLE_LIVE_GEOCODING=True):
            with patch.object(
                GeoDistanceEngine,
                "_geocode_us_census",
                return_value=(41.7850, -87.5950, "5300 S HYDE PARK BLVD, CHICAGO, IL, 60615"),
            ), patch.object(
                GeoDistanceEngine,
                "_osrm_driving_miles",
                return_value=3.45,
            ):
                res = self.client.post("/api/cart/check-address/", {
                    "street": "5300 S Hyde Park Blvd",
                    "city": "Chicago",
                    "state": "IL",
                    "zipCode": "60615",
                }, format="json")
                self.assertEqual(res.status_code, status.HTTP_200_OK)
                self.assertFalse(res.data["deliveryEligible"])
                self.assertEqual(res.data["distanceMiles"], 3.45)
                self.assertEqual(res.data["distanceMethod"], "us_census_osrm_driving")

    def test_nominatim_international_address_rejected(self):
        from unittest.mock import patch
        from django.test import override_settings

        with override_settings(ENABLE_LIVE_GEOCODING=True):
            with patch.object(
                GeoDistanceEngine,
                "_geocode_nominatim",
                return_value=(17.5020, 78.4261, "Jagadgirigutta, Hyderabad, Telangana, India"),
            ):
                res = self.client.post("/api/cart/check-address/", {
                    "street": "Road No 3, Jagadgirigutta, Hyderabad",
                    "zipCode": "500037",
                }, format="json")
                self.assertEqual(res.status_code, status.HTTP_200_OK)
                self.assertFalse(res.data["deliveryEligible"])
                self.assertGreater(res.data["distanceMiles"], 7000)
                self.assertIn("Hyderabad", res.data["matchedAddress"])

    def test_us_phone_validation_on_checkout_order(self):
        # Reject invalid 11-digit non-US leading-0 phone like 09866063125
        bad_res = self.client.post("/api/cart/checkout-order/", {
            "customer_name": "Phone Tester",
            "customer_email": "phone@test.com",
            "customer_phone": "09866063125",
            "fulfillment_type": "PICKUP",
            "items": [{"productId": self.product.id, "quantity": 1}],
        }, format="json")
        self.assertEqual(bad_res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("10-digit US phone", bad_res.data["error"])

        # Accept +1 or 10-digit Chicago number cleanly
        ok_res = self.client.post("/api/cart/checkout-order/", {
            "customer_name": "Phone Tester",
            "customer_email": "phone@test.com",
            "customer_phone": "+1 (773) 891-2416",
            "fulfillment_type": "PICKUP",
            "items": [{"productId": self.product.id, "quantity": 1}],
        }, format="json")
        self.assertEqual(ok_res.status_code, status.HTTP_201_CREATED)

    def test_coupon_admin_changelist_renders_percentage_and_fixed_coupons(self):
        from django.contrib.auth import get_user_model
        from django.test import Client
        Coupon.objects.create(
            code="FIXED5",
            discount_type="FIXED_AMOUNT",
            discount_value=5.00,
            min_order_subtotal_cents=2000,
        )
        User = get_user_model()
        admin_user = User.objects.create_superuser(email="supercoupon@hoagy.com", password="Pass1234!")
        web = Client()
        web.force_login(admin_user)
        resp = web.get("/admin/cart/coupon/")
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "WELCOME10")
        self.assertContains(resp, "$5.00 OFF")

    def test_reverse_geocode_endpoint_returns_street_and_eligibility(self):
        from unittest.mock import patch, MagicMock
        from django.test import override_settings

        mock_resp = MagicMock(status_code=200)
        mock_resp.json.return_value = {
            "display_name": "7300, South Shore Drive, Chicago, IL, 60649, USA",
            "address": {
                "house_number": "7300",
                "road": "South Shore Drive",
                "city": "Chicago",
                "state": "Illinois",
                "postcode": "60649",
            },
        }
        with override_settings(ENABLE_LIVE_GEOCODING=True):
            with patch("cart.services.geo.requests.get", return_value=mock_resp):
                with patch.object(GeoDistanceEngine, "_osrm_driving_miles", return_value=0.45):
                    res = self.client.post("/api/cart/reverse-geocode/", {
                        "latitude": 41.76398,
                        "longitude": -87.56063,
                    }, format="json")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertTrue(res.data["deliveryEligible"])
        self.assertEqual(res.data["street"], "7300 South Shore Drive")
        self.assertEqual(res.data["zipCode"], "60649")

    def test_guest_order_lookup_by_order_number_and_email(self):
        created = self.client.post("/api/cart/checkout-order/", {
            "customer_name": "Guest Orderer",
            "customer_email": "guest.track@example.com",
            "customer_phone": "(773) 891-2416",
            "fulfillment_type": "PICKUP",
            "items": [{"productId": self.product.id, "quantity": 1}],
        }, format="json")
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        order_num = created.data["orderNumber"]

        by_num = self.client.get(f"/api/orders/history/?lookup={order_num}")
        self.assertEqual(by_num.status_code, status.HTTP_200_OK)
        self.assertEqual(len(by_num.data), 1)
        self.assertEqual(by_num.data[0]["orderId"], order_num)

        by_email = self.client.get("/api/orders/history/?email=guest.track@example.com")
        self.assertEqual(by_email.status_code, status.HTTP_200_OK)
        self.assertEqual(len(by_email.data), 1)

    def test_session_cookie_with_frontend_origin_does_not_fail_csrf(self):
        from django.contrib.auth import get_user_model
        from django.test import Client
        import json

        User = get_user_model()
        admin_user = User.objects.create_superuser(email="csrfadmin@hoagy.com", password="Pass1234!")
        web = Client(enforce_csrf_checks=True)
        web.force_login(admin_user)

        res = web.post(
            "/api/cart/checkout-order/",
            data=json.dumps({
                "customer_name": "CSRF Tester",
                "customer_email": "csrf@test.com",
                "customer_phone": "(773) 891-2416",
                "fulfillment_type": "PICKUP",
                "items": [{"productId": self.product.id, "quantity": 1}],
            }),
            content_type="application/json",
            HTTP_ORIGIN="http://localhost:5175",
        )
        self.assertEqual(res.status_code, 201)
