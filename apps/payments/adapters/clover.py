import hashlib
import hmac
import os
import requests
from typing import Dict, Any, List, Optional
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
        self.platform_url = getattr(settings, "CLOVER_PLATFORM_API_URL", "https://apisandbox.dev.clover.com").rstrip("/")
        self.merchant_id = getattr(settings, "CLOVER_MERCHANT_ID", "")
        self.webhook_secret = getattr(settings, "CLOVER_WEBHOOK_SECRET", "")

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

    @staticmethod
    def build_hosted_checkout_line_items(order) -> List[Dict[str, Any]]:
        """
        Builds positive integer cent lineItems whose sum matches order.total_cents down to the penny.
        Clover Hosted Checkout rejects negative line items, so promo discounts reduce item totals
        proportionally before adding Tax, Delivery Fee, and Tip as distinct lines.
        """
        line_items: List[Dict[str, Any]] = []
        order_items = list(order.items.all())

        target_items_cents = max(0, int(order.subtotal_cents) - int(order.discount_cents))
        raw_items_cents = sum(int(it.line_total_cents) for it in order_items)

        if order_items:
            if int(order.discount_cents) == 0:
                for idx, it in enumerate(order_items):
                    qty = max(1, int(it.quantity))
                    unit_cents = int(it.unit_price_cents)
                    line_cents = int(it.line_total_cents)
                    note_parts = []
                    if idx == 0:
                        note_parts.append(f"Order #{order.order_number}")
                    if it.modifiers_summary:
                        note_parts.append(it.modifiers_summary)
                    note_text = " | ".join(note_parts)[:250]

                    if unit_cents * qty == line_cents:
                        entry = {"name": it.item_name[:120], "price": unit_cents, "unitQty": qty}
                    else:
                        entry = {"name": f"{qty}x {it.item_name}"[:120], "price": line_cents, "unitQty": 1}
                    if note_text:
                        entry["note"] = note_text
                    line_items.append(entry)
            else:
                # Proportionally distribute net discounted item subtotal with positive values
                allocated = 0
                item_allocs: List[int] = []
                for idx, it in enumerate(order_items):
                    if idx == len(order_items) - 1:
                        share = max(0, target_items_cents - allocated)
                    elif raw_items_cents > 0:
                        share = int(round((int(it.line_total_cents) / raw_items_cents) * target_items_cents))
                        allocated += share
                    else:
                        share = 0
                    item_allocs.append(share)

                for idx, (it, net_cents) in enumerate(zip(order_items, item_allocs)):
                    if net_cents <= 0 and idx > 0:
                        continue
                    qty = max(1, int(it.quantity))
                    note_parts = []
                    if idx == 0:
                        note_parts.append(f"Order #{order.order_number}")
                        if order.coupon_code_snapshot:
                            note_parts.append(f"Promo {order.coupon_code_snapshot} (-${order.discount_cents / 100:.2f})")
                    if it.modifiers_summary:
                        note_parts.append(it.modifiers_summary)
                    label = it.item_name if qty == 1 else f"{qty}x {it.item_name}"
                    line_items.append({
                        "name": label[:120],
                        "price": max(0, net_cents),
                        "unitQty": 1,
                        "note": " | ".join(note_parts)[:250],
                    })
        else:
            # Direct/minimal order fallback
            fallback_cents = max(0, target_items_cents or int(order.total_cents))
            line_items.append({
                "name": f"Hoagy House Order #{order.order_number}",
                "price": fallback_cents,
                "unitQty": 1,
            })

        from content.models import SiteSettings
        cfg = SiteSettings.get_pricing_config()

        if int(order.tax_cents) > 0:
            line_items.append({
                "name": f"Chicago Restaurant Meal Tax ({cfg['tax_rate_percent']:g}%)",
                "price": int(order.tax_cents),
                "unitQty": 1,
            })
        if int(order.delivery_fee_cents) > 0:
            line_items.append({
                "name": f"Local Delivery Fee (within {cfg['delivery_radius_miles']:g} miles)",
                "price": int(order.delivery_fee_cents),
                "unitQty": 1,
            })
        if int(order.tip_cents) > 0:
            line_items.append({
                "name": "Crew Tip",
                "price": int(order.tip_cents),
                "unitQty": 1,
            })

        return line_items

    def create_hosted_checkout(
        self,
        order,
        success_url: str = "",
        failure_url: str = "",
        cancel_url: str = "",
    ) -> Dict[str, Any]:
        """
        Creates a Clover Hosted Checkout session via POST /invoicingcheckoutservice/v1/checkouts.
        Supports Cards, Google Pay, and Apple Pay on Clover's hosted page.
        """
        if not self.private_token or not self.merchant_id:
            return {
                "success": False,
                "error_message": "Clover merchant credentials are not configured on the server.",
            }

        parts = (order.customer_name or "Hoagy Customer").strip().split(None, 1)
        first_name = parts[0][:64]
        last_name = (parts[1] if len(parts) > 1 else "Customer")[:64]

        payload: Dict[str, Any] = {
            "customer": {
                "firstName": first_name,
                "lastName": last_name,
                "email": order.customer_email,
                "phoneNumber": order.customer_phone,
            },
            "shoppingCart": {
                "lineItems": self.build_hosted_checkout_line_items(order),
            },
        }

        # Clover Hosted Checkout requires HTTPS redirect URLs (rejects http://localhost)
        https_redirects: Dict[str, str] = {}
        if success_url.startswith("https://"):
            https_redirects["success"] = success_url
        if failure_url.startswith("https://"):
            https_redirects["failure"] = failure_url
        if cancel_url.startswith("https://"):
            https_redirects["cancel"] = cancel_url
        if https_redirects:
            payload["redirectUrls"] = https_redirects

        headers = {
            "Authorization": f"Bearer {self.private_token}",
            "X-Clover-Merchant-Id": self.merchant_id,
            "Content-Type": "application/json",
        }
        url = f"{self.platform_url}/invoicingcheckoutservice/v1/checkouts"

        try:
            response = requests.post(url, headers=headers, json=payload, timeout=15)
            data = response.json()
        except (requests.RequestException, ValueError) as exc:
            return {
                "success": False,
                "error_message": f"Unable to reach Clover Hosted Checkout: {str(exc)}",
                "raw_response": {"error": str(exc)},
            }

        checkout_url = data.get("href", "") if isinstance(data, dict) else ""
        session_id = data.get("checkoutSessionId", "") if isinstance(data, dict) else ""

        if response.status_code not in (200, 201) or not checkout_url:
            err_msg = ""
            if isinstance(data, dict):
                err_msg = data.get("message") or ""
                if not err_msg and isinstance(data.get("errors"), list) and data["errors"]:
                    err_msg = str(data["errors"][0].get("error") or "")
            return {
                "success": False,
                "error_message": err_msg or "Failed to initialize Clover Hosted Checkout session.",
                "raw_response": data if isinstance(data, dict) else {"raw": str(data)},
            }

        return {
            "success": True,
            "checkout_url": checkout_url,
            "checkout_session_id": session_id,
            "has_https_redirect": bool(https_redirects),
            "raw_response": data,
        }

    def find_hosted_checkout_payment(
        self,
        order,
        min_created_ms: int = 0,
        claimed_payment_ids: Optional[set] = None,
        clover_payment_id: str = "",
        clover_order_id: str = "",
    ) -> Optional[Dict[str, Any]]:
        """
        Queries Clover Merchant Payments REST API to verify completed Hosted Checkout payment.
        """
        if not self.private_token or not self.merchant_id:
            return None

        headers = {
            "Authorization": f"Bearer {self.private_token}",
            "Content-Type": "application/json",
        }

        if clover_payment_id:
            try:
                r = requests.get(
                    f"{self.platform_url}/v3/merchants/{self.merchant_id}/payments/{clover_payment_id}?expand=cardTransaction",
                    headers=headers,
                    timeout=10,
                )
                if r.status_code == 200:
                    p = r.json()
                    if p.get("result") == "SUCCESS" and int(p.get("amount", 0)) == int(order.total_cents):
                        return p
            except (requests.RequestException, ValueError):
                pass

        try:
            r = requests.get(
                f"{self.platform_url}/v3/merchants/{self.merchant_id}/payments?expand=cardTransaction&limit=25",
                headers=headers,
                timeout=10,
            )
            if r.status_code != 200:
                return None
            elements = r.json().get("elements", [])
        except (requests.RequestException, ValueError):
            return None

        claimed = claimed_payment_ids or set()
        # First pass: exact order_number in payment note or matching clover_order_id
        for p in elements:
            pid = p.get("id", "")
            if not pid or pid in claimed:
                continue
            if p.get("result") != "SUCCESS":
                continue
            if int(p.get("amount", 0)) != int(order.total_cents):
                continue
            p_order_id = (p.get("order") or {}).get("id", "")
            note = str(p.get("note") or "")
            if clover_order_id and p_order_id == clover_order_id:
                return p
            if order.order_number and order.order_number in note:
                return p

        # Second pass: match unclaimed recent SUCCESS payment of exact cent total created after session start
        for p in elements:
            pid = p.get("id", "")
            if not pid or pid in claimed:
                continue
            if p.get("result") != "SUCCESS":
                continue
            if int(p.get("amount", 0)) != int(order.total_cents):
                continue
            created_ms = int(p.get("createdTime") or 0)
            if min_created_ms and created_ms < (min_created_ms - 120000):
                continue
            return p

        return None

    def verify_webhook_signature(self, raw_body: bytes, signature_header: str) -> bool:
        if not self.webhook_secret or not signature_header:
            return False
        computed = hmac.new(
            self.webhook_secret.encode("utf-8"),
            raw_body,
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(computed.lower(), signature_header.strip().lower())
