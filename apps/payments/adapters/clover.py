import os
import requests
from typing import Dict, Any, Optional
from django.conf import settings
from payments.adapters.base import PaymentGatewayInterface


class CloverPaymentAdapter(PaymentGatewayInterface):
    """
    Adapter implementing the Clover Ecommerce SCL Charges API.
    Handles tokenized cards via Clover Hosted iFrame (SAQ-A compliant).
    """

    def __init__(self):
        self.private_token = getattr(settings, "CLOVER_PRIVATE_TOKEN", "")
        self.api_url = getattr(settings, "CLOVER_ECOMMERCE_API_URL", "https://scl-sandbox.clover.com").rstrip("/")
        self.merchant_id = getattr(settings, "CLOVER_MERCHANT_ID", "")

    def process_charge(
        self,
        amount_cents: int,
        token: str,
        idempotency_key: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        allow_mock = getattr(settings, "ALLOW_MOCK_PAYMENTS", False)
        is_mock_token = (
            token.startswith("mock_token_")
            or token.startswith("clv_test_")
            or token in ("clv_declined", "clv_1A2B3C4D5E6F")
        )

        # Support deterministic testing ONLY when ALLOW_MOCK_PAYMENTS is explicitly enabled
        if is_mock_token:
            if not allow_mock:
                return {
                    "success": False,
                    "charge_id": "",
                    "status": "failed",
                    "paid": False,
                    "card_brand": "",
                    "card_last4": "",
                    "error_message": "Mock payment tokens are disabled in this environment.",
                    "raw_response": {
                        "error": {
                            "code": "mock_tokens_disabled",
                            "message": "Mock payment tokens are disabled in this environment.",
                        }
                    },
                }

            if token.startswith("mock_token_declined") or token == "clv_declined":
                return {
                    "success": False,
                    "charge_id": "",
                    "status": "failed",
                    "paid": False,
                    "card_brand": "visa",
                    "card_last4": "0002",
                    "error_message": "Your card was declined by the issuing bank.",
                    "raw_response": {"error": {"code": "card_declined", "message": "Card declined"}},
                }

            return {
                "success": True,
                "charge_id": f"ch_mock_{idempotency_key[:12]}",
                "status": "succeeded",
                "paid": True,
                "card_brand": "visa",
                "card_last4": "4242",
                "error_message": "",
                "raw_response": {
                    "id": f"ch_mock_{idempotency_key[:12]}",
                    "status": "succeeded",
                    "paid": True,
                    "amount": amount_cents,
                    "currency": "usd",
                    "source": {"brand": "visa", "last4": "4242"},
                },
            }

        if not self.private_token:
            return {
                "success": False,
                "charge_id": "",
                "status": "error",
                "paid": False,
                "card_brand": "",
                "card_last4": "",
                "error_message": "Clover private token is not configured on the server.",
                "raw_response": {"error": "Missing CLOVER_PRIVATE_TOKEN"},
            }

        headers = {
            "Authorization": f"Bearer {self.private_token}",
            "Content-Type": "application/json",
            "Idempotency-Key": idempotency_key,
        }

        payload = {
            "amount": int(amount_cents),
            "currency": "usd",
            "source": token,
            "ecomind": "ecom",
        }

        if metadata:
            order_num = metadata.get("order_number", "")
            payload["description"] = f"Hoagy House Chicago - Order {order_num}".strip()
            payload["metadata"] = metadata

        url = f"{self.api_url}/v1/charges"

        try:
            response = requests.post(url, headers=headers, json=payload, timeout=15)
            data = response.json()
        except (requests.RequestException, ValueError) as e:
            return {
                "success": False,
                "charge_id": "",
                "status": "error",
                "paid": False,
                "card_brand": "",
                "card_last4": "",
                "error_message": f"Failed to connect to Clover payment network: {str(e)}",
                "raw_response": {"error": str(e)},
            }

        paid = data.get("paid", False)
        charge_id = data.get("id", "")
        charge_status = data.get("status", "failed")

        # Extract card metadata safely
        source_data = data.get("source") or data.get("card") or {}
        brand = source_data.get("brand", "card")
        last4 = source_data.get("last4", "")

        error_msg = ""
        if not paid:
            err_dict = data.get("error", {})
            error_msg = err_dict.get("message") or "Payment authorization declined."

        return {
            "success": response.status_code == 200 and paid,
            "charge_id": charge_id,
            "status": charge_status,
            "paid": paid,
            "card_brand": brand,
            "card_last4": last4,
            "error_message": error_msg,
            "raw_response": data,
        }

    def refund_charge(
        self,
        charge_id: str,
        amount_cents: Optional[int] = None,
        reason: str = "requested_by_customer",
    ) -> Dict[str, Any]:
        if charge_id.startswith("ch_mock_") and getattr(settings, "ALLOW_MOCK_PAYMENTS", False):
            return {
                "success": True,
                "refund_id": f"ref_mock_{charge_id}",
                "status": "succeeded",
                "amount": amount_cents,
            }

        headers = {
            "Authorization": f"Bearer {self.private_token}",
            "Content-Type": "application/json",
        }
        payload = {"reason": reason}
        if amount_cents:
            payload["amount"] = int(amount_cents)

        url = f"{self.api_url}/v1/charges/{charge_id}/refunds"
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=15)
            data = response.json()
            err_dict = data.get("error", {}) if isinstance(data, dict) else {}
            return {
                "success": response.status_code == 200,
                "refund_id": data.get("id", ""),
                "status": data.get("status", "unknown"),
                "error_message": err_dict.get("message", "") if response.status_code != 200 else "",
                "raw_response": data,
            }
        except (requests.RequestException, ValueError) as e:
            return {
                "success": False,
                "refund_id": "",
                "status": "error",
                "error_message": str(e),
                "raw_response": {"error": str(e)},
            }
