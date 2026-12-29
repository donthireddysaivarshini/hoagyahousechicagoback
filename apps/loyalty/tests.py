from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from cart.models import Coupon
from catalog.models import Category, ModifierGroup, ModifierOption, Product, ProductVariant
from loyalty.models import (
    CustomerLoyaltyAccount,
    LoyaltyReward,
    LoyaltySettings,
    LoyaltyTransaction,
)
from loyalty.services import LoyaltyError, LoyaltyService
from orders.models import ApplicationOrder
from payments.views import _mark_hosted_order_paid

User = get_user_model()


class LoyaltyEngineAndAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            email="loyalfan@chicago.com",
            password="StrongPassword123!",
            full_name="Loyal Customer",
        )
        self.category = Category.objects.create(name="Hot Sandwiches", slug="sandwiches", sort_order=1)
        self.sandwich = Product.objects.create(
            category=self.category,
            name="Hoagy Jim Shoe",
            price_cents=1099,
            img="images/italian-beef-sandwich.webp",
            is_in_stock=True,
        )
        self.variant_6 = ProductVariant.objects.create(
            product=self.sandwich,
            name="6 Inch",
            price_cents=1099,
            is_default=True,
            is_available=True,
        )
        self.variant_12 = ProductVariant.objects.create(
            product=self.sandwich,
            name="12 Inch",
            price_cents=1499,
            is_default=False,
            is_available=True,
        )
        self.mod_group = ModifierGroup.objects.create(name="Extras", selection_type="MULTI")
        self.free_mod = ModifierOption.objects.create(modifier_group=self.mod_group, name="Sweet Peppers", price_cents=0)
        self.paid_mod = ModifierOption.objects.create(modifier_group=self.mod_group, name="Extra Meat", price_cents=350)
        self.sandwich.modifier_groups.add(self.mod_group)

        self.cfg = LoyaltySettings.get_active_config()
        self.reward = LoyaltyReward.objects.create(
            name="Free 6-Inch Sandwich",
            reward_description="1,000 pts for 1 free 6-inch sandwich",
            product=self.sandwich,
            variant=self.variant_6,
            points_required=1000,
            is_active=True,
            is_primary_featured=True,
        )

    def test_point_calculation_rates_and_rounding_policies(self):
        self.assertEqual(LoyaltyService.calculate_points_for_spend(100, self.cfg), 10)     # $1 -> 10 pts
        self.assertEqual(LoyaltyService.calculate_points_for_spend(1000, self.cfg), 100)   # $10 -> 100 pts
        self.assertEqual(LoyaltyService.calculate_points_for_spend(10000, self.cfg), 1000) # $100 -> 1000 pts

        # Nearest whole number rounding default: $9.99 -> 99.9 -> 100; $1.04 -> 10.4 -> 10
        self.assertEqual(LoyaltyService.calculate_points_for_spend(999, self.cfg), 100)
        self.assertEqual(LoyaltyService.calculate_points_for_spend(104, self.cfg), 10)

        # Changing policy & earn rate dynamically in settings updates calculation immediately
        self.cfg.rounding_policy = "FLOOR"
        self.cfg.save()
        self.assertEqual(LoyaltyService.calculate_points_for_spend(999, self.cfg), 99)

        self.cfg.points_per_dollar = 5
        self.cfg.rounding_policy = "ROUND"
        self.cfg.save()
        self.assertEqual(LoyaltyService.calculate_points_for_spend(1000, self.cfg), 50)

        self.cfg.is_enabled = False
        self.cfg.save()
        self.assertEqual(LoyaltyService.calculate_points_for_spend(10000, self.cfg), 0)

    def test_earned_points_exclude_tax_delivery_tip_and_apply_after_coupons(self):
        Coupon.objects.create(code="SAVE10", discount_type="PERCENTAGE", discount_value=Decimal("10.00"))
        self.client.force_authenticate(user=self.user)
        res = self.client.post("/api/cart/checkout-order/", {
            "customer": {
                "fullName": "Loyal Customer",
                "email": self.user.email,
                "phone": "7738912416",
            },
            "fulfillmentType": "DELIVERY",
            "deliveryAddress": {"street": "7116 S Yates Blvd", "zipCode": "60649"},
            "couponCode": "SAVE10",
            "tipAmount": 5.00,
            "items": [{"productId": self.sandwich.id, "variantId": self.variant_12.id, "quantity": 1}],
        }, format="json")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        order = ApplicationOrder.objects.get(id=res.data["orderId"])
        # Unpaid order MUST NOT award points yet
        acct = LoyaltyService.get_or_create_account(self.user)
        self.assertEqual(acct.current_balance, 0)

        # Paid subtotal = $14.99 (1499c); 10% off coupon = 150c -> net subtotal = 1349c -> 134.9 -> 135 pts
        # (Tax, $3.99 delivery fee, and $5 tip are excluded!)
        _mark_hosted_order_paid(order, {"id": "CLV-PAY-1", "order": {"id": "CLV-ORD-1"}})
        # Simulate duplicate webhook / repeated confirm call -> MUST NOT double credit
        _mark_hosted_order_paid(order, {"id": "CLV-PAY-1", "order": {"id": "CLV-ORD-1"}})
        order.mark_preparing()
        order.mark_completed()

        acct.refresh_from_db()
        self.assertEqual(acct.current_balance, 135)
        self.assertEqual(acct.lifetime_earned, 135)
        self.assertEqual(
            LoyaltyTransaction.objects.filter(order=order, transaction_type="EARNED").count(),
            1,
        )

    def test_guest_checkout_works_normally_without_earning_or_redeeming_points(self):
        res = self.client.post("/api/cart/checkout-order/", {
            "customer": {
                "fullName": "Walk In Guest",
                "email": "guestonly@chicago.com",
                "phone": "7738912416",
            },
            "fulfillmentType": "PICKUP",
            "items": [{"productId": self.sandwich.id, "variantId": self.variant_6.id, "quantity": 1}],
        }, format="json")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data["loyalty"]["pointsToEarn"], 0)
        self.assertEqual(res.data["loyalty"]["potentialGuestPoints"], 110)

        order = ApplicationOrder.objects.get(id=res.data["orderId"])
        order.mark_confirmed()
        self.assertEqual(LoyaltyTransaction.objects.filter(order=order).count(), 0)

        # Unauthenticated guest trying to redeem reward is rejected
        redeem_res = self.client.post("/api/cart/checkout-order/", {
            "customer": {"fullName": "Guest", "email": "guest@chicago.com", "phone": "7738912416"},
            "fulfillmentType": "PICKUP",
            "items": [],
            "rewardRedemptions": [{"rewardId": self.reward.id}],
        }, format="json")
        self.assertEqual(redeem_res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_zero_dollar_pickup_reward_redemption_and_paid_extras_and_cancellation_restore(self):
        # Seed 1,000 pts onto customer account via admin adjustment
        LoyaltyService.adjust_points_by_admin(self.user, 1000, "Starter demo balance")
        self.client.force_authenticate(user=self.user)

        # Attempt to redeem twice in one order -> rejected (max 1 per order)
        dup_res = self.client.post("/api/cart/checkout-order/", {
            "customer": {"fullName": "Loyal Customer", "email": self.user.email, "phone": "7738912416"},
            "fulfillmentType": "PICKUP",
            "items": [],
            "rewardRedemptions": [{"rewardId": self.reward.id}, {"rewardId": self.reward.id}],
        }, format="json")
        self.assertEqual(dup_res.status_code, status.HTTP_400_BAD_REQUEST)

        # 1) Solo $0.00 Store Pickup reward order completes cleanly WITHOUT Clover payment!
        res_zero = self.client.post("/api/cart/checkout-order/", {
            "customer": {"fullName": "Loyal Customer", "email": self.user.email, "phone": "7738912416"},
            "fulfillmentType": "PICKUP",
            "items": [],
            "rewardRedemptions": [{"rewardId": self.reward.id, "modifierIds": [self.free_mod.id]}],
        }, format="json")
        self.assertEqual(res_zero.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res_zero.data["cents"]["grandTotalCents"], 0)
        self.assertFalse(res_zero.data["requiresPayment"])
        self.assertEqual(res_zero.data["status"], "CONFIRMED")
        self.assertEqual(res_zero.data["paymentStatus"], "PAID")
        self.assertTrue(res_zero.data["order"]["items"][0]["isLoyaltyReward"])

        acct = LoyaltyService.get_or_create_account(self.user)
        self.assertEqual(acct.current_balance, 0)
        self.assertEqual(acct.lifetime_redeemed, 1000)

        # Cannot redeem again with 0 balance
        res_insufficient = self.client.post("/api/cart/checkout-order/", {
            "customer": {"fullName": "Loyal Customer", "email": self.user.email, "phone": "7738912416"},
            "fulfillmentType": "PICKUP",
            "items": [],
            "rewardRedemptions": [{"rewardId": self.reward.id}],
        }, format="json")
        self.assertEqual(res_insufficient.status_code, status.HTTP_400_BAD_REQUEST)

        # Cancelling the reward order restores all 1,000 points idempotently!
        order_zero = ApplicationOrder.objects.get(id=res_zero.data["orderId"])
        order_zero.mark_cancelled(reason="Customer requested cancel")
        acct.refresh_from_db()
        self.assertEqual(acct.current_balance, 1000)
        self.assertEqual(acct.lifetime_redeemed, 0)

        # 2) Redeeming free reward + paid extra modifier ($3.50) charges ONLY paid extra + tax
        res_paid_mod = self.client.post("/api/cart/checkout-order/", {
            "customer": {"fullName": "Loyal Customer", "email": self.user.email, "phone": "7738912416"},
            "fulfillmentType": "PICKUP",
            "items": [],
            "rewardRedemptions": [{"rewardId": self.reward.id, "modifierIds": [self.paid_mod.id]}],
        }, format="json")
        self.assertEqual(res_paid_mod.status_code, status.HTTP_201_CREATED)
        self.assertTrue(res_paid_mod.data["requiresPayment"])
        self.assertEqual(res_paid_mod.data["cents"]["subtotalCents"], 350)  # Base sandwich $0, extra meat $3.50
        acct.refresh_from_db()
        self.assertEqual(acct.current_balance, 0)

        # Paid extra confirms -> earns 35 pts ($3.50 * 10); then REFUNDED reverses earned + restores 1000 redeemed
        order_mod = ApplicationOrder.objects.get(id=res_paid_mod.data["orderId"])
        order_mod.mark_confirmed()
        acct.refresh_from_db()
        self.assertEqual(acct.current_balance, 35)

        order_mod.payment_status = "REFUNDED"
        order_mod.save(update_fields=["payment_status", "updated_at"])
        acct.refresh_from_db()
        self.assertEqual(acct.current_balance, 1000)

    def test_loyalty_endpoints_and_admin_console(self):
        LoyaltyService.adjust_points_by_admin(self.user, 650, "VIP bonus")

        cfg_res = self.client.get("/api/loyalty/config/")
        self.assertEqual(cfg_res.status_code, status.HTTP_200_OK)
        self.assertTrue(cfg_res.data["settings"]["isEnabled"])
        self.assertEqual(cfg_res.data["primaryReward"]["pointsRequired"], 1000)

        self.client.force_authenticate(user=self.user)
        acct_res = self.client.get("/api/loyalty/account/")
        self.assertEqual(acct_res.status_code, status.HTTP_200_OK)
        self.assertEqual(acct_res.data["account"]["currentBalance"], 650)
        self.assertEqual(acct_res.data["progress"]["progressPercent"], 65)
        self.assertEqual(acct_res.data["progress"]["pointsRemaining"], 350)

        # Admin changelist analytics + manual negative adjustment guard
        admin_user = User.objects.create_superuser(email="loyaltyadmin@chicago.com", password="AdminPass123!")
        web = Client()
        web.force_login(admin_user)
        admin_res = web.get(reverse("admin:loyalty_customerloyaltyaccount_changelist"))
        self.assertEqual(admin_res.status_code, 200)
        self.assertContains(admin_res, "Points Issued")
        self.assertContains(admin_res, "Outstanding Balance")

        with self.assertRaises(LoyaltyError):
            LoyaltyService.adjust_points_by_admin(self.user, -700, "Over-deduct test", admin_user=admin_user)

    def test_failed_payment_restores_points_and_dynamic_rules_update(self):
        # Verify dynamic settings & reward switching ($1 = 5 pts, 500 pts = 12-inch variant)
        self.cfg.points_per_dollar = 5
        self.cfg.save(update_fields=["points_per_dollar", "updated_at"])
        self.reward.variant = self.variant_12
        self.reward.points_required = 500
        self.reward.name = "Free 12-Inch Sandwich"
        self.reward.save(update_fields=["variant", "points_required", "name", "updated_at"])

        LoyaltyService.adjust_points_by_admin(self.user, 500, "Dynamic reward test")
        self.client.force_authenticate(user=self.user)

        cfg_res = self.client.get("/api/loyalty/config/")
        self.assertEqual(cfg_res.status_code, status.HTTP_200_OK)
        self.assertEqual(cfg_res.data["settings"]["pointsPerDollar"], 5)
        self.assertEqual(cfg_res.data["primaryReward"]["pointsRequired"], 500)
        self.assertEqual(cfg_res.data["primaryReward"]["variantName"], "12 Inch")

        # Redeem 500 pts + $3.50 paid extra modifier -> payment starts UNPAID
        res = self.client.post("/api/cart/checkout-order/", {
            "customer": {"fullName": "Loyal Customer", "email": self.user.email, "phone": "7738912416"},
            "fulfillmentType": "PICKUP",
            "items": [],
            "rewardRedemptions": [{"rewardId": self.reward.id, "modifierIds": [self.paid_mod.id]}],
        }, format="json")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(res.data["requiresPayment"])
        acct = LoyaltyService.get_or_create_account(self.user)
        self.assertEqual(acct.current_balance, 0)

        # Simulate failed payment -> points restored automatically
        order = ApplicationOrder.objects.get(id=res.data["orderId"])
        order.payment_status = "FAILED"
        order.save(update_fields=["payment_status", "updated_at"])
        acct.refresh_from_db()
        self.assertEqual(acct.current_balance, 500)
        self.assertEqual(acct.lifetime_redeemed, 0)

        # Non-staff customer cannot open Django Admin loyalty pages
        non_staff = Client()
        non_staff.force_login(self.user)
        deny_res = non_staff.get(reverse("admin:loyalty_loyaltysettings_changelist"))
        self.assertIn(deny_res.status_code, (302, 403))

        # Admin changelist search & filter endpoints render cleanly
        admin_user = User.objects.create_superuser(email="superadmin2@chicago.com", password="AdminPass123!")
        web = Client()
        web.force_login(admin_user)
        self.assertEqual(web.get(reverse("admin:loyalty_loyaltyreward_changelist")).status_code, 200)
        self.assertEqual(web.get(reverse("admin:loyalty_loyaltytransaction_changelist")).status_code, 200)
