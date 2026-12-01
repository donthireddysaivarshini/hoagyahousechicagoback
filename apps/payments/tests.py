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
