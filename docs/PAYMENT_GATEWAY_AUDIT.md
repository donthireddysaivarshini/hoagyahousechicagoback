# Payment Gateway Audit Report — Razorpay & Clover

## 1. Executive Summary
A full repository search across both the **Hoagy House Chicago frontend (`HoagyHouseChicago/src/`)** and **Hoagy House backend (`backend/`)**, alongside the **`reference_projects/shruthis-backend/`**, yields two clear findings:
1. **Razorpay Status in Hoagy House**: **NOT IMPLEMENTED (0 references)** in either Hoagy House frontend or Hoagy House backend. Razorpay exists **only** inside the `reference_projects/shruthis-backend/` reference repository (`payments/razorpay_client.py` & `payments/views.py`).
2. **Clover Status in Hoagy House**: **BACKEND-ONLY ADAPTER IMPLEMENTED + FRONTEND MOCK CARD FORM**. The backend implements `CloverPaymentAdapter` (`POST /v1/charges`) and idempotency tracking, while the React `CheckoutPage.tsx` displays simulated card `<input>` fields and submits a static test string (`"mock_token_visa_4242"`) instead of Clover's real Hosted iFrame tokenization SDK.

---

## 2. Detailed Implementation Status Matrix

### 2.1 Razorpay Audit Across Repositories

| Capability | Hoagy House Frontend | Hoagy House Backend | Shruthi's Choice (`reference_projects/`) | Audit Status Classification |
| :--- | :--- | :--- | :--- | :--- |
| **Razorpay SDK (`razorpay`)** | Absent (`0` imports) | Absent (`0` references in `requirements.txt` or code) | Installed; `payments/razorpay_client.py` initializes `razorpay.Client` (`INR` currency) | **Not Implemented in Hoagy House** *(Reference Only)* |
| **Order Creation (`client.order.create`)** | Absent | Absent | `orders/views.py` `CheckoutView` calls `create_order(total_amount)` | **Not Implemented in Hoagy House** |
| **Razorpay Checkout UI** | Absent | N/A | N/A (backend ref) | **Not Implemented in Hoagy House** |
| **Signature Verification** | Absent | Absent | `payments/views.py` `VerifyPaymentView` verifies `razorpay_signature` | **Not Implemented in Hoagy House** |
| **Webhooks (`X-Razorpay-Signature`)** | Absent | Absent | `payments/views.py` `RazorpayWebhookView` handles `payment.captured` & `payment.failed` | **Not Implemented in Hoagy House** |

> **Finding**: There is **zero** broken or conflicting Razorpay code inside Hoagy House Chicago. No Razorpay teardown is required.

---

### 2.2 Clover Payment Integration Audit in Hoagy House

| Capability | Inspected Location | Actual Observed Behavior | Classification | Notes & Gaps Found |
| :--- | :--- | :--- | :--- | :--- |
| **Clover Public Config Endpoint** | `backend/apps/payments/views.py` (`PaymentConfigView` at `GET /api/payments/config/`) | Returns `CLOVER_PUBLIC_KEY` (`apiAccessKey`), `CLOVER_MERCHANT_ID` (`RBTV5BG94XV61`), `CLOVER_ENV` (`sandbox`), `sdkUrl` (`https://checkout.sandbox.dev.clover.com/sdk.js`), `taxRate`, `deliveryFee`. | **Backend-Only** | Frontend `api.ts` defines `getPaymentConfig()`, **but `CheckoutPage.tsx` never calls it!** |
| **Clover Hosted iFrame SDK (`sdk.js`)** | `HoagyHouseChicago/index.html` & `CheckoutPage.tsx` (lines 367–456) | `CheckoutPage.tsx` renders labeled *"Clover Hosted iFrame"* box containing **plain local HTML `<input>` fields** prefilled with `"4111"` / `"12/28"` / `"123"`, **NOT Clover's cross-origin Hosted iFrame**! `sdk.js` is never loaded. | **Frontend Simulated / Mock UI** *(Critical PCI Gap for Live Cards)* | In production, real card numbers MUST be captured inside Clover's `Elements` iFrame so raw PAN/CVV never touch our DOM or server. |
| **Clover Tokenization (`clover.createToken()`)** | `CheckoutPage.tsx` lines 163–171 | `handleSubmitOrder` checks `cardDigits.endsWith("0002")` and sends hardcoded `"mock_token_visa_4242"` (or `"mock_token_declined"`). | **Frontend Mock** | Must be wired to `clover.createToken()` once Clover iFrame mounts (keeping a clear sandbox test toggle only in non-prod dev if desired). |
| **Clover SCL Charge Execution** | `backend/apps/payments/adapters/clover.py` (`CloverPaymentAdapter.process_charge`) | Calls `POST {CLOVER_ECOMMERCE_API_URL}/v1/charges` with `Bearer CLOVER_PRIVATE_TOKEN` and `Idempotency-Key`. | **Backend-Only (Untested Against Live Sandbox)** | **Important Notice**: Lines 25–48 intercept any token starting with `mock_token_` or `clv_test_` locally without hitting Clover! Additionally: <br/>1. `settings.py` sets `CLOVER_ECOMMERCE_API_URL` fallback to `https://scl-sandbox.dev.clover.com` whereas Clover docs & `08_CLOVER_PAYMENT_INTEGRATION.md` note `https://scl-sandbox.clover.com` vs `.dev.clover.com` — live sandbox endpoint reachability must be verified with a real tokenized PAKMS test card!<br/>2. **Production Risk**: Local `mock_token_` bypass in `clover.py` MUST be disabled when `DEBUG=False` / `CLOVER_ENV=production` so attackers cannot submit `"mock_token_free_food"` to get free orders marked `PAID`! |
| **Amount Integrity Verification** | `backend/apps/payments/views.py` (`ProcessChargeView`) | Reads `amount_cents = request.data.get("amount_cents")` directly from the HTTP request body without verifying `amount_cents == order.total_cents`! | **Broken Security Boundary** | **Critical Bug**: A malicious client could create a `$50.00` order (`order_id=10`) and call `/api/payments/charge/` with `amount_cents: 100` (`$1.00`), causing `order.status = "CONFIRMED"` and `order.payment_status = "PAID"` for `$1.00`! Backend MUST force `amount_cents = order.total_cents` whenever `order_id` is present. |
| **Idempotency & Audit Storage** | `backend/apps/payments/models.py` (`PaymentAttempt`) | `idempotency_key = CharField(unique=True)` prevents duplicate charges; saves `clover_charge_id`, `card_brand`, `card_last4`, `raw_response`. | **Fully Implemented (Backend)** | Works cleanly; `PaymentAttempt` requires `order` validation + server-enforced amount. |
| **Clover Webhooks & Refunds** | `CloverPaymentAdapter.refund_charge()` | Refund method exists on adapter, **not exposed** in Admin actions or views; **no Clover webhook receiver** exists for async chargebacks/refunds. | **Partially Implemented / Missing Webhook** | Add Django Admin "Refund via Clover" action (superuser only) and optional webhook signature listener. |

---

## 3. Recommended Remediation Plan (For Client Approval)
1. **Enforce Order Amount Server-Side**: `ProcessChargeView` must derive charge amount strictly from `order.total_cents` (never trusting client `amount_cents`).
2. **Disable Mock Bypass in Production**: Guard `mock_token_` handling strictly behind `settings.DEBUG and settings.ALLOW_MOCK_PAYMENTS`.
3. **Mount Real Clover Hosted iFrame (`checkout.sandbox.dev.clover.com/sdk.js`)** in `CheckoutPage.tsx` (preserving exact dark/gold form styling around the Clover mounted field containers) and test with official Clover Sandbox test cards.
4. **Add Admin Refund Action** with confirmation logging in `PaymentAttemptAdmin` / `ApplicationOrderAdmin`.
