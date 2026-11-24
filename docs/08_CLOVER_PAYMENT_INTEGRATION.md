# 08. Clover Payment Integration & Decoupled Architecture

## 1. Architectural Mandate: Payment Gateway Decoupling
To protect the restaurant's operational independence, **Clover is utilized strictly as an electronic payment gateway**, NOT as the primary database for products, categories, modifiers, or orders.

### Decoupling Rules:
1. **Catalog Sovereignty**: The Django database is the single source of truth for all menu items, prices, descriptions, and modifiers.
2. **Order Sovereignty**: Order lifecycle, customer records, and addresses reside in Django. Clover receives only the financial charge request (`amount_cents`, `currency`, `source_token`).
3. **Pluggable Adapter Pattern**: Payment logic is encapsulated behind a `PaymentGatewayInterface` so the restaurant can swap or add payment providers (e.g. Stripe, Square, Apple Pay) without altering cart or order code.

---

## 2. PCI DSS SAQ-A Compliance & Hosted Tokenization

Under the Payment Card Industry Data Security Standard (PCI DSS), handling unencrypted Primary Account Numbers (PAN) or CVVs triggers strict, expensive SAQ-D audit requirements. 

Hoagy House implements **PCI DSS SAQ-A** compliance via **Clover Hosted Tokenization**:
- Raw card numbers, expiry dates, and CVVs are entered into an **isolated iFrame** served directly from Clover's PCI-certified domain (`checkout.clover.com`).
- The merchant website (Hoagy House frontend) cannot read, inspect, or intercept keystrokes inside the iFrame.
- Clover's SDK transmits card details directly to Clover's secure tokenization vault and returns a single-use token (e.g. `clv_1A2B3C4D5E6F`).
- **Zero raw card data ever touches Hoagy House servers or database**.

```mermaid
sequenceDiagram
    autonumber
    actor Customer
    participant Browser as Hoagy House Web App
    participant CloverFrame as Clover Hosted iFrame (checkout.clover.com)
    participant CloverVault as Clover Tokenization Vault
    participant Django as Django Backend API
    participant CloverAPI as Clover SCL Gateway (/v1/charges)

    Customer->>CloverFrame: Enters Cardholder Name, Card #, Exp, CVV
    Customer->>Browser: Clicks "Place Order"
    Browser->>CloverFrame: clover.createToken()
    CloverFrame->>CloverVault: Direct secure transmission (HTTPS TLS 1.3)
    CloverVault-->>Browser: Returns Single-Use Token `clv_XXXX`
    Note over Browser,Django: No card numbers ever sent to Hoagy House!
    Browser->>Django: POST /api/payments/charge/ { orderId, token: "clv_XXXX", idempotencyKey }
    Django->>CloverAPI: POST /v1/charges { amount: 3922, currency: "usd", source: "clv_XXXX" }
    CloverAPI-->>Django: HTTP 200 { id: "ch_998877", status: "succeeded", card: { brand: "visa", last4: "4242" } }
    Django->>Django: Persist PaymentTransaction record & mark order PAID
    Django-->>Browser: Returns Success Confirmation
```

---

## 3. Clover API Specifications

### 3.1 Environments & Base URLs
- **Sandbox**: `https://scl-sandbox.clover.com/v1/charges`
  - Merchant ID: `RBTV5BG94XV61` ("Hoagy House Test")
- **Production**: `https://scl.clover.com/v1/charges`

### 3.2 Authentication Headers
```http
POST /v1/charges HTTP/1.1
Host: scl-sandbox.clover.com
Authorization: Bearer <CLOVER_PRIVATE_KEY>
Content-Type: application/json
Accept: application/json
```

### 3.3 Outbound Charge Payload Structure
```json
{
  "amount": 3922,
  "currency": "usd",
  "source": "clv_1A2B3C4D5E6F7G8H",
  "capture": true,
  "description": "Hoagy House Chicago - Order HH-2610-8F92",
  "metadata": {
    "order_number": "HH-2610-8F92",
    "customer_email": "marcus.j@example.com",
    "fulfillment": "DELIVERY"
  }
}
```

---

## 4. Idempotency & Double-Charge Prevention
Network timeouts between Django and Clover can cause checkout retries. To guarantee that a customer is never double-billed:
1. When checkout begins, the client or server generates a unique `idempotency_key` (e.g. `uuid4()` combined with `order_id`).
2. The `PaymentTransaction` database model enforces a `unique=True` constraint on `idempotency_key`.
3. Before dispatching an HTTP request to Clover, Django checks if a successful transaction already exists for this key.
4. If a request times out, retries with the same idempotency key are safely returned without duplicating the charge.

---

## 5. Error Handling & Failure Mapping

| Clover API Error Code | HTTP Status | User-Friendly Message | Next Action |
| :--- | :--- | :--- | :--- |
| `card_declined` | 402 | *"Your card was declined. Please verify your billing details or try another card."* | Customer enters different payment method. |
| `insufficient_funds` | 402 | *"Transaction declined due to insufficient funds. Please use an alternative card."* | Customer switches card. |
| `expired_card` | 402 | *"The expiration date provided has passed. Please check your card."* | Customer updates card expiry. |
| `incorrect_cvc` | 402 | *"The 3- or 4-digit security code (CVV) does not match. Please re-enter."* | Customer corrects CVV. |
| `processing_error` | 502 | *"The payment network is temporarily unresponsive. Please retry in a moment."* | User retries checkout. |
