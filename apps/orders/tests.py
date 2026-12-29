from django.test import TestCase
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status
from orders.models import ApplicationOrder, ApplicationOrderItem
from catalog.models import Category, Product

User = get_user_model()


class OrderModelTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Famous Hoagies", slug="famous-hoagies")
        self.product = Product.objects.create(
            category=self.category,
            name="Famous Chicago Sweet Steak",
            price_cents=1199,
        )

    def test_order_number_auto_generation(self):
        order = ApplicationOrder.objects.create(
            customer_name="Test Customer",
            customer_email="test@chicago.com",
            customer_phone="773-555-0001",
            total_cents=1500,
        )
        self.assertTrue(order.order_number.startswith("HH-"))
        self.assertEqual(len(order.order_number.split("-")), 3)

    def test_order_state_machine_transitions(self):
        order = ApplicationOrder.objects.create(
            customer_name="Chef Marcus",
            customer_email="marcus@hoagy.com",
            customer_phone="773-555-0002",
            fulfillment_type="PICKUP",
            total_cents=2000,
        )
        self.assertEqual(order.status, "RECEIVED")
        self.assertEqual(order.payment_status, "UNPAID")

        # Confirm
        order.mark_confirmed()
        self.assertEqual(order.status, "CONFIRMED")
        self.assertEqual(order.payment_status, "PAID")

        # Preparing
        order.mark_preparing()
        self.assertEqual(order.status, "PREPARING")

        # Ready (pickup)
        order.mark_ready()
        self.assertEqual(order.status, "READY_FOR_PICKUP")

        # Completed
        order.mark_completed()
        self.assertEqual(order.status, "COMPLETED")

    def test_order_ready_delivery_transition(self):
        order = ApplicationOrder.objects.create(
            customer_name="Delivery Customer",
            customer_email="del@hoagy.com",
            customer_phone="773-555-0003",
            fulfillment_type="DELIVERY",
            delivery_address="7300 S Shore Dr",
            total_cents=2500,
        )
        order.mark_ready()
        self.assertEqual(order.status, "OUT_FOR_DELIVERY")

    def test_kot_ticket_generation(self):
        order = ApplicationOrder.objects.create(
            customer_name="Elena Ticket",
            customer_email="elena@ticket.com",
            customer_phone="773-555-9988",
            fulfillment_type="PICKUP",
            subtotal_cents=2398,
            tax_cents=246,
            total_cents=2644,
        )
        ApplicationOrderItem.objects.create(
            order=order,
            product=self.product,
            item_name="Famous Chicago Sweet Steak",
            unit_price_cents=1199,
            quantity=2,
            modifiers_summary="French Hoagy, Sweet Peppers",
            line_total_cents=2398,
        )
        ticket = order.get_kot_ticket()
        self.assertIn("HOAGY HOUSE CHICAGO", ticket)
        self.assertIn(order.order_number, ticket)
        self.assertIn("Famous Chicago Sweet Steak", ticket)
        self.assertIn("100% PORK FREE", ticket)


class OrderAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            email="orderapi@southside.com",
            password="SecurePassword999!"
        )
        self.order = ApplicationOrder.objects.create(
            user=self.user,
            customer_name="Order API Customer",
            customer_email="orderapi@southside.com",
            customer_phone="773-555-4321",
            fulfillment_type="PICKUP",
            subtotal_cents=1500,
            tax_cents=154,
            total_cents=1654,
            status="CONFIRMED",
            payment_status="PAID"
        )
        ApplicationOrderItem.objects.create(
            order=self.order,
            item_name="Steak Burger",
            unit_price_cents=1500,
            quantity=1,
            line_total_cents=1500,
        )

    def test_get_order_detail_by_id(self):
        response = self.client.get(f"/api/v1/orders/{self.order.id}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["customerName"], "Order API Customer")
        self.assertEqual(response.data["orderId"], self.order.order_number)
        self.assertEqual(len(response.data["items"]), 1)

    def test_get_order_detail_by_order_number(self):
        response = self.client.get(f"/api/v1/orders/{self.order.order_number}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["order_number"], self.order.order_number)

    def test_get_nonexistent_order_returns_404(self):
        response = self.client.get("/api/v1/orders/999999/")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_order_history_authenticated(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get("/api/v1/orders/history/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["customer_email"], "orderapi@southside.com")

    def test_order_history_by_email_query(self):
        response = self.client.get("/api/v1/orders/history/?email=orderapi@southside.com")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_order_status_transition_api(self):
        # Unauthenticated / non-staff request should be denied
        unauth_res = self.client.post(f"/api/v1/orders/{self.order.id}/transition/", {
            "status": "PREPARING"
        }, format="json")
        self.assertIn(unauth_res.status_code, (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN))

        # Authenticate as kitchen staff / admin
        staff = User.objects.create_user(
            email="kitchenstaff@hoagyhouse.com",
            password="StaffPassword123!",
            is_staff=True,
        )
        self.client.force_authenticate(user=staff)

        # Progress to PREPARING
        res = self.client.post(f"/api/v1/orders/{self.order.id}/transition/", {
            "status": "PREPARING"
        }, format="json")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["status"], "PREPARING")

        # Progress to READY
        res2 = self.client.post(f"/api/v1/orders/{self.order.id}/transition/", {
            "status": "READY"
        }, format="json")
        self.assertEqual(res2.status_code, status.HTTP_200_OK)
        self.assertEqual(res2.data["status"], "READY_FOR_PICKUP")

        # Invalid status should return 400
        res3 = self.client.post(f"/api/v1/orders/{self.order.id}/transition/", {
            "status": "NONEXISTENT_STATUS"
        }, format="json")
        self.assertEqual(res3.status_code, status.HTTP_400_BAD_REQUEST)

    def test_order_receipt_endpoint(self):
        response = self.client.get(f"/api/v1/orders/{self.order.id}/receipt/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("ticket", response.data)
        self.assertIn("HOAGY HOUSE CHICAGO", response.data["ticket"])

    def test_immutable_order_modifier_snapshots_survive_menu_price_changes(self):
        from catalog.models import Category, Product, ProductVariant, ModifierGroup, ModifierOption
        cat = Category.objects.create(name="Hot Sandwiches Test", slug="hot-sandwiches-test")
        prod = Product.objects.create(category=cat, name="Hoagy Beef Snap", price_cents=999)
        var = ProductVariant.objects.create(product=prod, name="12 Inch", price_cents=1499, is_default=False)
        grp = ModifierGroup.objects.create(name="Choice of Bread", selection_type="SINGLE")
        opt = ModifierOption.objects.create(modifier_group=grp, name="Garlic Brioche", price_cents=75)

        res = self.client.post("/api/cart/checkout-order/", {
            "customer_name": "Snapshot Tester",
            "customer_email": "snap@test.com",
            "customer_phone": "773-555-7777",
            "fulfillment_type": "PICKUP",
            "items": [{
                "productId": prod.id,
                "variantId": var.id,
                "modifier_ids": [opt.id],
                "quantity": 1,
            }],
        }, format="json")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        order_num = res.data["orderNumber"]

        # Mutate prices & delete option afterwards
        var.price_cents = 2199
        var.save()
        opt.delete()

        # Verify historical order & modifier snapshots stayed immutable
        hist = self.client.get(f"/api/orders/{order_num}/")
        self.assertEqual(hist.status_code, status.HTTP_200_OK)
        item = hist.data["items"][0]
        self.assertEqual(item["variantName"], "12 Inch")
        self.assertEqual(item["basePriceCents"], 1499)
        self.assertEqual(item["modifierSnapshots"][0]["optionName"], "Garlic Brioche")
        self.assertEqual(item["modifierSnapshots"][0]["priceCents"], 75)

    def test_pickup_and_delivery_proxy_queues_filter_accurately(self):
        from orders.models import PickupOrderProxy, DeliveryOrderProxy
        ApplicationOrder.objects.create(
            customer_name="Pickup Guest",
            customer_email="p@test.com",
            customer_phone="773-555-1111",
            fulfillment_type="PICKUP",
            total_cents=1200,
        )
        ApplicationOrder.objects.create(
            customer_name="Delivery Guest",
            customer_email="d@test.com",
            customer_phone="773-555-2222",
            fulfillment_type="DELIVERY",
            delivery_address="7300 S Shore Dr",
            total_cents=1600,
        )
        pickup_types = set(PickupOrderProxy.objects.filter(fulfillment_type="PICKUP").values_list("fulfillment_type", flat=True))
        delivery_types = set(DeliveryOrderProxy.objects.filter(fulfillment_type="DELIVERY").values_list("fulfillment_type", flat=True))
        self.assertEqual(pickup_types, {"PICKUP"})
        self.assertEqual(delivery_types, {"DELIVERY"})

    def test_coupon_snapshot_and_reorder_unit_price_in_serializer(self):
        from catalog.models import Category, Product
        from cart.models import Coupon
        cat = Category.objects.create(name="Burgers Snap", slug="burgers-snap")
        prod = Product.objects.create(category=cat, name="Quarter Pounder Snap", price_cents=1000)
        coupon = Coupon.objects.create(
            code="SAVE10TEST",
            discount_type="PERCENTAGE",
            discount_value=10,
            is_active=True,
        )
        res = self.client.post("/api/cart/checkout-order/", {
            "customer_name": "Coupon Snap",
            "customer_email": "coupon@test.com",
            "customer_phone": "773-555-8888",
            "fulfillment_type": "PICKUP",
            "coupon_code": "SAVE10TEST",
            "items": [{"productId": prod.id, "quantity": 2}],
        }, format="json")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        order_num = res.data["orderNumber"]
        coupon.refresh_from_db()
        self.assertEqual(coupon.times_used, 1)

        detail = self.client.get(f"/api/orders/{order_num}/")
        self.assertEqual(detail.status_code, status.HTTP_200_OK)
        self.assertEqual(detail.data["couponCode"], "SAVE10TEST")
        self.assertEqual(detail.data["items"][0]["unitPrice"], 10.0)
        self.assertEqual(detail.data["items"][0]["numericPrice"], 20.0)
        self.assertEqual(detail.data["items"][0]["productId"], prod.id)

    def test_order_admin_inline_status_dropdown_save_and_pagination(self):
        from django.test import Client
        from django.urls import reverse
        admin_user = User.objects.create_superuser(email="ordersadmin@hoagy.com", password="Pass1234!")
        web = Client()
        web.force_login(admin_user)

        for url_name in (
            "admin:orders_applicationorder_changelist",
            "admin:orders_pickuporderproxy_changelist",
            "admin:orders_deliveryorderproxy_changelist",
        ):
            url = reverse(url_name)
            res = web.get(url)
            self.assertEqual(res.status_code, 200)
            self.assertContains(res, "20 / page")
            self.assertContains(res, "30 / page")

            res30 = web.get(url + "?per_page=30")
            self.assertEqual(res30.status_code, 200)

        # Verify inline Save updates order status and API returns new statusLabel for frontend
        main_url = reverse("admin:orders_applicationorder_changelist")
        res_save = web.post(
            main_url,
            {
                "form-TOTAL_FORMS": "1",
                "form-INITIAL_FORMS": "1",
                "form-MIN_NUM_FORMS": "0",
                "form-MAX_NUM_FORMS": "1000",
                "form-0-id": str(self.order.id),
                "form-0-status": "READY_FOR_PICKUP",
                "_save": "Save",
            },
        )
        self.assertEqual(res_save.status_code, 302)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, "READY_FOR_PICKUP")

        api_res = self.client.get(f"/api/orders/history/?lookup={self.order.order_number}")
        self.assertEqual(api_res.status_code, status.HTTP_200_OK)
        self.assertEqual(api_res.data[0]["status"], "READY_FOR_PICKUP")
        self.assertEqual(api_res.data[0]["statusLabel"], "Ready for Pickup")

    def test_order_history_by_phone_query_and_smart_lookup(self):
        formatted_order = ApplicationOrder.objects.create(
            customer_name="Phone Lookup Guest",
            customer_email="phoneguest@chicago.com",
            customer_phone="+1 (773) 891-2416",
            fulfillment_type="PICKUP",
            total_cents=1299,
        )

        # Direct phone query using plain 10 digits matches formatted "+1 (773) 891-2416"
        res_plain = self.client.get("/api/orders/history/?phone=7738912416")
        self.assertEqual(res_plain.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res_plain.data), 1)
        self.assertEqual(res_plain.data[0]["orderId"], formatted_order.order_number)

        # Smart lookup query detects phone formatting like "(773) 555-4321"
        res_smart = self.client.get("/api/orders/history/?lookup=(773)%20555-4321")
        self.assertEqual(res_smart.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res_smart.data), 1)
        self.assertEqual(res_smart.data[0]["orderId"], self.order.order_number)

        # Short/invalid phone rejects cleanly with 400
        res_invalid = self.client.get("/api/orders/history/?phone=12345")
        self.assertEqual(res_invalid.status_code, status.HTTP_400_BAD_REQUEST)

        # Guest email lookup also finds orders linked to user account email even if checkout typed another receipt email
        receipt_diff_order = ApplicationOrder.objects.create(
            user=self.user,
            customer_name="Account Owner",
            customer_email="alternate_receipt@chicago.com",
            customer_phone="+1 (773) 891-0000",
            fulfillment_type="PICKUP",
            total_cents=1599,
        )
        res_acct_email = self.client.get(f"/api/orders/history/?email={self.user.email}")
        self.assertEqual(res_acct_email.status_code, status.HTTP_200_OK)
        found_ids = {o["orderId"] for o in res_acct_email.data}
        self.assertIn(receipt_diff_order.order_number, found_ids)
