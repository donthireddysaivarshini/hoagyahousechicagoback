from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from rest_framework import status
from orders.models import ApplicationOrder
from payments.models import PaymentAttempt
from payments.adapters import CloverPaymentAdapter


class PaymentAdapterTests(TestCase):
    def setUp(self):
        self.adapter = CloverPaymentAdapter()

    @override_settings(ALLOW_MOCK_PAYMENTS=True)
    def test_mock_successful_charge(self):
        result = self.adapter.process_charge(
            amount_cents=2500,
            token="mock_token_success_visa",
            idempotency_key="idem-test-1234",
            metadata={"order_number": "HH-0001"}
        )
        self.assertTrue(result["success"])
        self.assertTrue(result["paid"])
        self.assertEqual(result["card_brand"], "visa")
        self.assertEqual(result["card_last4"], "4242")
        self.assertIn("ch_mock_", result["charge_id"])

    @override_settings(ALLOW_MOCK_PAYMENTS=True)
    def test_mock_declined_charge(self):
        result = self.adapter.process_charge(
            amount_cents=1500,
            token="mock_token_declined",
            idempotency_key="idem-test-5678"
        )
        self.assertFalse(result["success"])
        self.assertFalse(result["paid"])
        self.assertIn("declined", result["error_message"].lower())

    @override_settings(ALLOW_MOCK_PAYMENTS=False)
    def test_mock_tokens_rejected_when_disabled(self):
        result = self.adapter.process_charge(
            amount_cents=1500,
            token="mock_token_visa",
            idempotency_key="idem-test-blocked"
        )
        self.assertFalse(result["success"])
        self.assertFalse(result["paid"])
        self.assertIn("disabled", result["error_message"].lower())


class PaymentAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.order = ApplicationOrder.objects.create(
            customer_name="South Shore Customer",
            customer_email="customer@southshore.com",
            customer_phone="773-555-1234",
            total_cents=3500,
            status="PENDING_PAYMENT",
            payment_status="UNPAID"
        )

    def test_payment_config_endpoint(self):
        response = self.client.get("/api/v1/payments/config/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("apiAccessKey", response.data)
        self.assertIn("merchantId", response.data)
        self.assertIn("taxRate", response.data)
        self.assertEqual(response.data["taxRate"], 0.1025)
        self.assertEqual(response.data["deliveryRadiusMiles"], 3.0)

    def test_process_charge_missing_token(self):
        response = self.client.post("/api/v1/payments/charge/", {
            "amount_cents": 3500,
            "order_id": self.order.id
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Missing payment source token", response.data["error"])

    def test_process_charge_invalid_amount(self):
        response = self.client.post("/api/v1/payments/charge/", {
            "source": "mock_token_valid",
            "amount_cents": 0,
            "order_id": self.order.id
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    @override_settings(ALLOW_MOCK_PAYMENTS=True)
    def test_successful_charge_updates_order_and_creates_attempt(self):
        response = self.client.post("/api/v1/payments/charge/", {
            "source": "mock_token_valid",
            "amount_cents": 3500,
            "order_id": self.order.id,
            "idempotency_key": "key-order-success-01"
        }, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["success"])
        self.assertEqual(response.data["status"], "confirmed")
        self.assertEqual(response.data["card_brand"], "visa")

        # Verify order state machine transition
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, "CONFIRMED")
        self.assertEqual(self.order.payment_status, "PAID")

        # Verify PaymentAttempt saved
        attempt = PaymentAttempt.objects.get(idempotency_key="key-order-success-01")
        self.assertEqual(attempt.amount_cents, 3500)
        self.assertEqual(attempt.status, "succeeded")
        self.assertEqual(attempt.card_last4, "4242")

    @override_settings(ALLOW_MOCK_PAYMENTS=True)
    def test_tampered_amount_rejected_against_order_total(self):
        response = self.client.post("/api/v1/payments/charge/", {
            "source": "mock_token_valid",
            "amount_cents": 1,
            "order_id": self.order.id,
            "idempotency_key": "key-tamper-01"
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("does not match", response.data["error"])

    @override_settings(ALLOW_MOCK_PAYMENTS=True)
    def test_double_charge_on_already_paid_order_rejected(self):
        self.order.payment_status = "PAID"
        self.order.save()
        response = self.client.post("/api/v1/payments/charge/", {
            "source": "mock_token_valid",
            "amount_cents": 3500,
            "order_id": self.order.id,
            "idempotency_key": "key-double-01"
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("already paid", response.data["error"])

    @override_settings(ALLOW_MOCK_PAYMENTS=True)
    def test_idempotent_replay_prevents_duplicate_charge(self):
        # First charge
        res1 = self.client.post("/api/v1/payments/charge/", {
            "source": "mock_token_valid",
            "amount_cents": 3500,
            "order_id": self.order.id,
            "idempotency_key": "key-idempotent-replay"
        }, format="json")
        self.assertEqual(res1.status_code, status.HTTP_200_OK)
        self.assertFalse(res1.data.get("replayed", False))

        # Replay with same key
        res2 = self.client.post("/api/v1/payments/charge/", {
            "source": "mock_token_valid",
            "amount_cents": 3500,
            "order_id": self.order.id,
            "idempotency_key": "key-idempotent-replay"
        }, format="json")
        self.assertEqual(res2.status_code, status.HTTP_200_OK)
        self.assertTrue(res2.data.get("replayed"))

        # Verify only 1 PaymentAttempt exists
        count = PaymentAttempt.objects.filter(idempotency_key="key-idempotent-replay").count()
        self.assertEqual(count, 1)

    @override_settings(ALLOW_MOCK_PAYMENTS=True)
    def test_declined_charge_updates_order_failure(self):
        response = self.client.post("/api/v1/payments/charge/", {
            "source": "mock_token_declined",
            "amount_cents": 3500,
            "order_id": self.order.id,
            "idempotency_key": "key-declined-01"
        }, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])
        self.assertEqual(response.data["status"], "declined")

        self.order.refresh_from_db()
        self.assertEqual(self.order.payment_status, "FAILED")


class HostedCheckoutTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.order = ApplicationOrder.objects.create(
            customer_name="Alex Morgan",
            customer_email="alex@chicago.com",
            customer_phone="+1 (773) 891-2416",
            subtotal_cents=2000,
            discount_cents=200,
            coupon_code_snapshot="WELCOME10",
            tax_cents=185,
            delivery_fee_cents=399,
            total_cents=2384,
            status="RECEIVED",
            payment_status="UNPAID",
        )
        from orders.models import ApplicationOrderItem
        ApplicationOrderItem.objects.create(
            order=self.order,
            item_name="Hoagy Philly Steak",
            unit_price_cents=1000,
            quantity=2,
            line_total_cents=2000,
            modifiers_summary="Choice of Bread: French Hoagy Roll",
        )

    def test_line_items_match_exact_total_cents_with_discount(self):
        line_items = CloverPaymentAdapter.build_hosted_checkout_line_items(self.order)
        total = sum(int(item["price"]) * int(item.get("unitQty", 1)) for item in line_items)
        self.assertEqual(total, self.order.total_cents)
        for item in line_items:
            self.assertGreaterEqual(int(item["price"]), 0)

    def test_hosted_checkout_omits_http_redirects_and_uses_https_when_valid(self):
        from unittest.mock import patch, MagicMock
        mock_resp = MagicMock(status_code=200)
        mock_resp.json.return_value = {
            "href": "https://sandbox.dev.clover.com/pay-checkout/sess-abc",
            "checkoutSessionId": "sess-abc",
        }
        with patch("payments.adapters.clover.requests.post", return_value=mock_resp) as m_post:
            res = self.client.post("/api/v1/payments/hosted-checkout/", {
                "order_id": self.order.id,
                "success_url": "http://localhost:5175/confirmation",
            }, format="json")
            self.assertEqual(res.status_code, status.HTTP_200_OK)
            self.assertEqual(res.data["checkoutUrl"], "https://sandbox.dev.clover.com/pay-checkout/sess-abc")
            self.assertFalse(res.data["hasHttpsRedirect"])
            sent_payload = m_post.call_args.kwargs["json"]
            self.assertNotIn("redirectUrls", sent_payload)

            res_https = self.client.post("/api/v1/payments/hosted-checkout/", {
                "order_id": self.order.id,
                "success_url": "https://hoagyhousechicago.com/confirmation",
            }, format="json")
            self.assertEqual(res_https.status_code, status.HTTP_200_OK)
            self.assertTrue(res_https.data["hasHttpsRedirect"])
            sent_https_payload = m_post.call_args.kwargs["json"]
            self.assertEqual(
                sent_https_payload["redirectUrls"]["success"],
                "https://hoagyhousechicago.com/confirmation",
            )

    def test_verify_hosted_checkout_confirms_order(self):
        from unittest.mock import patch, MagicMock
        PaymentAttempt.objects.create(
            order=self.order,
            source_token="sess-verify-1",
            amount_cents=self.order.total_cents,
            status="pending",
            idempotency_key="hc-verify-1",
        )
        mock_resp = MagicMock(status_code=200)
        mock_resp.json.return_value = {
            "elements": [
                {
                    "id": "CLV_PAY_999",
                    "order": {"id": "CLV_ORD_888"},
                    "amount": self.order.total_cents,
                    "result": "SUCCESS",
                    "createdTime": int(self.order.created_at.timestamp() * 1000) + 5000,
                    "cardTransaction": {"cardType": "VISA", "last4": "4242"},
                }
            ]
        }
        with patch("payments.adapters.clover.requests.get", return_value=mock_resp):
            res = self.client.post("/api/v1/payments/hosted-checkout/verify/", {
                "order_id": self.order.id,
                "checkout_session_id": "sess-verify-1",
            }, format="json")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertTrue(res.data["paid"])
        self.order.refresh_from_db()
        self.assertEqual(self.order.payment_status, "PAID")
        self.assertEqual(self.order.status, "CONFIRMED")
        self.assertEqual(self.order.clover_order_id, "CLV_ORD_888")

    @override_settings(CLOVER_WEBHOOK_SECRET="super-secret-clover")
    def test_clover_webhook_hmac_verification(self):
        import hmac, hashlib
        body = b'{"paymentId":"P123","status":"DECLINED"}'
        res_bad = self.client.post(
            "/api/v1/payments/webhooks/clover/",
            data=body,
            content_type="application/json",
            HTTP_X_CLOVER_HMAC_SHA256="bad-sig",
        )
        self.assertEqual(res_bad.status_code, status.HTTP_401_UNAUTHORIZED)

        valid_sig = hmac.new(b"super-secret-clover", body, hashlib.sha256).hexdigest()
        res_ok = self.client.post(
            "/api/v1/payments/webhooks/clover/",
            data=body,
            content_type="application/json",
            HTTP_X_CLOVER_HMAC_SHA256=valid_sig,
        )
        self.assertEqual(res_ok.status_code, status.HTTP_200_OK)
