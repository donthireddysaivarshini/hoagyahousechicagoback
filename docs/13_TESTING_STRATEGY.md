# 13. Comprehensive Testing Strategy

## 1. Overview
The Hoagy House Chicago platform requires rigorous automated testing to safeguard payment processing, accurate menu customization, Chicago tax compliance, and delivery zone boundary enforcement.

---

## 2. Test Pyramid & Tooling
- **Test Runner**: `pytest` & `pytest-django`
- **Coverage Tool**: `pytest-cov` (Targeting $\ge 85\%$ test coverage on critical order/payment paths)
- **HTTP Mocking**: `responses` and `unittest.mock` for isolating Clover SCL and Google APIs
- **Factory Tooling**: `factory_boy` for reproducible fixtures (Users, Products, ModifierGroups, Orders)

```
        / \
       /   \     E2E Contract Tests (Vite UI <-> Django API) [10%]
      /-----\
     /       \   Integration Tests (Clover Mock, Cart Calculation, DB) [30%]
    /---------\
   /           \ Unit Tests (Models, Tax, Haversine 3-Mile, Modifiers) [60%]
  /-------------\
```

---

## 3. Unit Testing Specifications

### 3.1 Order Number Generation (`apps.orders.tests.test_order_number`)
- **UT-01**: Test format matches regex `^HH-\d{4}-[23456789ABCDEFGHJKLMNPQRSTUVWXYZ]{4}$`.
- **UT-02**: Test that ambiguous characters (`0`, `O`, `1`, `I`) are never generated.
- **UT-03**: Test collision handling: generate 10,000 order numbers in loop; ensure 100% uniqueness.

### 3.2 Pricing & Tax Calculation (`apps.cart.tests.test_pricing`)
- **UT-04**: Test Chicago tax: `$10.00` subtotal yields exactly `$1.025` ($1.03 rounded) tax amount.
- **UT-05**: Test modifier additions: Product ($11.99) + Garlic Brioche ($0.75) + Extra Meat ($3.50) = $16.24 unit total.
- **UT-06**: Test coupon discounts: Fixed discount ($5.00 off $25) vs percentage discount (10% off).
- **UT-07**: Test minimum order constraint for coupons: applying a coupon on subtotal below threshold throws validation error.

### 3.3 Geolocation & 3-Mile Haversine Radius (`apps.cart.tests.test_geo`)
- **UT-08 (Inside Boundary)**: Coordinates `(41.7610, -87.5750)` (South Shore, ~0.6 miles from restaurant) -> Allowed, distance calculated $\le 3.0$.
- **UT-09 (Boundary Edge)**: Coordinates `(41.7940, -87.5850)` (Hyde Park, ~2.8 miles away) -> Allowed.
- **UT-10 (Outside Boundary)**: Coordinates `(41.8300, -87.6100)` (Bronzeville, ~5.2 miles away) -> Throws `OUT_OF_DELIVERY_ZONE` error.
- **UT-11 (Water Boundary)**: Coordinates in Lake Michigan -> Geocoder rejects invalid street address.

---

## 4. Integration & Payment Mocking

### 4.1 Mock Clover Payment Gateway (`apps.payments.tests.test_clover_adapter`)
- **IT-01 (Successful Charge)**:
  - Mock Clover `/v1/charges` responding with HTTP 200 and charge ID `ch_123456`.
  - Verify `PaymentTransaction` record created with status `SUCCEEDED`.
  - Verify `Order.payment_status` transitions to `PAID` and `Order.order_status` transitions to `CONFIRMED`.
- **IT-02 (Declined Card)**:
  - Mock Clover `/v1/charges` responding with HTTP 402 `card_declined`.
  - Verify `PaymentTransaction` created with status `FAILED`.
  - Verify `Order.payment_status` remains `FAILED`; order is not sent to kitchen.
- **IT-03 (Network Timeout / Retry)**:
  - Mock initial network failure; customer retries with same `idempotency_key`.
  - Verify system handles idempotency without double-billing.

---

## 5. Automated CI/CD Test Pipeline
```yaml
# GitHub Actions / Test Runner Configuration
name: Django Backend Test Suite
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - name: Install Dependencies
        run: pip install -r backend/requirements.txt
      - name: Run Pytest
        run: pytest backend/apps --cov=backend/apps --cov-report=term-missing
      - name: Verify Migrations Check
        run: python backend/manage.py makemigrations --check --dry-run
```
