# 15. Phase-Wise Implementation Plan & Roadmap (Phases 0 to 10)

## 1. Overview & Phased Roadmap Summary
To guarantee stability, zero regressions, and strict adherence to client requirements, backend development is structured into **11 disciplined phases (Phase 0 through Phase 10)**.

```
[Phase 0: Architecture & Research] (Current Phase - Docs & Client Sign-off)
       │
       ▼
[Phase 1: Environment Baseline & Custom User Model]
       │
       ▼
[Phase 2: Product Catalog & Dynamic Modifier Engine]
       │
       ▼
[Phase 3: Cart Pricing, Chicago Tax & 3-Mile Geo-Engine]
       │
       ▼
[Phase 4: Google OAuth 2.0 & Customer Profiles]
       │
       ▼
[Phase 5: Clover Payment Tokenization & Charges Adapter]
       │
       ▼
[Phase 6: Order Lifecycle & Kitchen Management System]
       │
       ▼
[Phase 7: Frontend Integration & Contract Harmonization]
       │
       ▼
[Phase 8: Security Hardening, Edge Cases & Boundary Testing]
       │
       ▼
[Phase 9: Staging Deployment & Production Readiness]
       │
       ▼
[Phase 10: Client Handover & Operations Runbook]
```

---

## 2. Phase-by-Phase Execution Details

### Phase 0: Requirements, Architecture & Project Audit (CURRENT)
- **Goal**: Full audit of existing projects, deep research into QSR e-commerce best practices, authoring 15 technical specification documents, and identifying client decision points.
- **Deliverables**:
  - `backend/docs/01_PROJECT_OVERVIEW.md` through `15_PHASE_WISE_IMPLEMENTATION_PLAN.md`.
  - Verified Clover sandbox merchant connectivity (`RBTV5BG94XV61`).
  - Audited Shruthi's Choice architectural patterns.
- **Sign-off Condition**: Client reviews and approves Phase 0 deliverables and confirms pending decisions.

---

### Phase 1: Environment Baseline, Admin Theme & Custom User Model
- **Goal**: Establish the production-ready Django project structure with modern dependencies, database migrations, and the custom user identity model.
- **Key Tasks**:
  1. Install dependencies: `django-jazzmin`, `djangorestframework`, `django-cors-headers`, `django-allauth`, `dj-rest-auth`, `djangorestframework-simplejwt`, `python-decouple`, `geopy`.
  2. Implement `apps.authentication.models.CustomUser` (email as unique primary key, no username, `google_sub`, `phone_number`).
  3. Implement `apps.authentication.models.SavedAddress` (max 3 addresses per user, Chicago zip code validator).
  4. Configure `django-jazzmin` dark theme settings in `settings.py`.
- **Testing & Verification**:
  - `python manage.py makemigrations && python manage.py migrate` executes with zero errors.
  - Create superuser and verify Jazzmin login at `/admin/`.
- **Git Commit**: `feat(core): setup environment, jazzmin admin theme, and custom user model`

---

### Phase 2: Menu Catalog & Dynamic Modifier Engine
- **Goal**: Build the data layer and REST endpoints for categories, food products, and modifier groups (Bread, Peppers, Extras, Sauces).
- **Key Tasks**:
  1. Build models: `Category`, `Product`, `ModifierGroup`, `ModifierOption`, `ProductModifierGroup`.
  2. Implement "86-list" (`is_available` boolean flags with list_editable in Jazzmin admin).
  3. Seed initial 8 categories and 85 menu items matching `items.json` and `ProductDetailModal.tsx`.
  4. Expose REST endpoints: `GET /api/catalog/categories/` and `GET /api/catalog/products/` with modifier nested serializers.
- **Testing & Verification**:
  - Query `/api/catalog/products/?category=sandwiches` and verify modifier options (Brioche +$0.75, Extra meat +$3.50).
  - Toggle an item out-of-stock in admin and verify instant API reflection.
- **Git Commit**: `feat(catalog): implement categories, products, and dynamic food modifier engine`

---

### Phase 3: Cart Pricing, Chicago Tax & 3-Mile Geo-Engine
- **Goal**: Implement the server-side price calculation, 10.25% Chicago restaurant tax, and strict 3-mile delivery boundary enforcement.
- **Key Tasks**:
  1. Build `apps.cart.services.PricingEngine`:
     - Recalculates product base price + selected modifier adjustments.
     - Computes statutory Chicago sales tax: `subtotal * 0.1025`.
     - Applies `$3.99` delivery fee for delivery orders.
  2. Build `apps.cart.services.GeoDistanceEngine`:
     - Computes Haversine geodesic distance from `(41.7656, -87.5663)`.
     - Rejects any address exceeding 3.0 miles with HTTP 400 `OUT_OF_DELIVERY_ZONE`.
  3. Build `Coupon` validation engine (`apps.cart.models.Coupon`).
  4. Expose `POST /api/cart/calculate/`.
- **Testing & Verification**:
  - Test calculation endpoint with various modifier combinations.
  - Test addresses inside South Shore ($\le 3.0$ mi) -> Allowed.
  - Test addresses outside South Shore ($> 3.0$ mi) -> Rejection verified.
- **Git Commit**: `feat(cart): implement pricing engine, 10.25% chicago tax, and 3-mile delivery validator`

---

### Phase 4: Google OAuth 2.0 & Customer Management
- **Goal**: Enable frictionless Google One-Tap authentication and customer address management.
- **Key Tasks**:
  1. Configure `allauth` Google provider with Client ID and Secret.
  2. Implement `apps.authentication.views.GoogleSocialLoginView` extending `SocialLoginView`.
  3. Expose `POST /api/auth/google/` returning SimpleJWT access and refresh tokens.
  4. Implement `SavedAddressViewSet` (`GET`, `POST`, `DELETE /api/addresses/`) with $\le 3$ address enforcement.
  5. Implement `GET /api/auth/me/` returning customer profile and recent orders.
- **Testing & Verification**:
  - Test Google OAuth token exchange.
  - Verify JWT refresh and access token rotation.
- **Git Commit**: `feat(auth): integrate google oauth 2.0, jwt lifecycle, and saved addresses`

---

### Phase 5: Clover Payment Tokenization & Charges Adapter
- **Goal**: Implement PCI DSS SAQ-A compliant credit card payment processing via Clover SCL API.
- **Key Tasks**:
  1. Build abstract `PaymentGatewayInterface` in `apps.payments.interfaces`.
  2. Implement `apps.payments.adapters.clover.CloverPaymentAdapter`:
     - Calls Clover SCL `/v1/charges` using `clover_token`.
     - Passes order amount in cents, currency `usd`, and metadata.
  3. Implement `PaymentTransaction` database model with `idempotency_key` unique constraint.
  4. Expose `GET /api/payments/config/` and `POST /api/payments/charge/`.
- **Testing & Verification**:
  - Execute charge against Clover Sandbox with valid test token -> HTTP 200, charge recorded.
  - Test declined card and error code mapping.
  - Test idempotency retry -> prevents duplicate charge.
- **Git Commit**: `feat(payments): implement decoupled clover payment charges adapter and idempotency`

---

### Phase 6: Order Lifecycle & Kitchen Management System
- **Goal**: Build the order creation, non-sequential numbering, state machine, and Jazzmin kitchen console.
- **Key Tasks**:
  1. Build models: `Order`, `OrderItem`, `OrderItemModifier`.
  2. Implement `generate_order_number()` (`HH-YYMM-XXXX` format).
  3. Build `POST /api/cart/checkout-order/` creating pending order.
  4. Implement order state transition machine (`RECEIVED` -> `CONFIRMED` -> `PREPARING` -> `READY` -> `COMPLETED`).
  5. Customize `OrderAdmin` in Jazzmin with status badges, order timeline, and printable kitchen tickets.
- **Testing & Verification**:
  - Full order creation -> payment -> confirmation flow.
  - Verify order number uniqueness and historical data immutability.
- **Git Commit**: `feat(orders): implement order lifecycle, order numbering, and kitchen admin console`

---

### Phase 7: Frontend Integration & Contract Harmonization
- **Goal**: Connect the existing React Vite frontend (`HoagyHouseChicago/`) to the Django API without breaking UI styling or existing components.
- **Key Tasks**:
  1. Configure frontend environment variables (`VITE_API_BASE_URL=http://localhost:8000/api`).
  2. Connect `src/services/api.ts` to live Django endpoints for catalog, cart calculation, and checkout.
  3. Embed Clover Hosted iFrame SDK into `CheckoutPage.tsx` payment step.
  4. Verify live order tracking screen receives real-time order updates.
- **Testing & Verification**:
  - End-to-end user journey in browser: Browse -> Customize Hoagy -> Calculate Cart -> Enter Address -> Pay via Clover Sandbox -> View Order Confirmation.
- **Git Commit**: `feat(frontend): connect react ui to django api and clover hosted fields`

---

### Phase 8: Security Hardening, Edge Cases & Boundary Testing
- **Goal**: Audit security boundaries, rate limiting, and write comprehensive automated test suites.
- **Key Tasks**:
  1. Write unit tests for pricing, tax, modifiers, and Haversine geocoding.
  2. Write integration tests mocking Clover charge scenarios.
  3. Configure DRF throttling (`AnonRateThrottle`, `PaymentAttemptThrottle`).
  4. Audit CORS, CSRF, and SQL injection protections.
- **Testing & Verification**:
  - `pytest --cov` achieves $\ge 85\%$ test coverage on order and payment apps.
  - Rate limiting successfully blocks rapid submission floods.
- **Git Commit**: `test(security): add test suite, rate limiting, and security hardening`

---

### Phase 9: Staging Deployment & Production Readiness
- **Goal**: Prepare production deployment configuration with PostgreSQL, Gunicorn, Nginx, and SSL.
- **Key Tasks**:
  1. Configure PostgreSQL database settings and connection pooling.
  2. Author `gunicorn.conf.py` and `nginx.conf` reverse proxy template.
  3. Configure environment variable validation and secret key rotation guidelines.
  4. Verify SSL/TLS and security headers (`HSTS`, `X-Frame-Options`).
- **Testing & Verification**:
  - Staging environment passes all health checks and end-to-end checkout.
- **Git Commit**: `chore(deploy): author production deployment configuration, nginx, and gunicorn specs`

---

### Phase 10: Client Handover & Operations Runbook
- **Goal**: Train restaurant ownership and kitchen managers on daily operations.
- **Deliverables**:
  - Kitchen Staff Quick-Start Cheat Sheet (How to check orders, toggle 86 items, print tickets).
  - Owner Financial Reconciliation Guide (Reconciling Django orders with Clover Merchant portal).
  - Final project sign-off and production go-live.
