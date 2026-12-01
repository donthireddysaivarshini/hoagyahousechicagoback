# 15. Phase-Wise Implementation Plan & Roadmap (Post-Audit Revision)

## 1. Execution Governance & Mandatory Per-Phase Protocol

Every implementation phase following client approval of **Phase 0** must strictly follow this **10-step completion standard**:

1. **Backend Implementation**: Models, migrations, serializers, views, validators, and business logic.
2. **Necessary Frontend Integration**: React SPA updates strictly preserving approved UI/visual design and subject to approval.
3. **Admin Verification**: Manual verification in Django Jazzmin Admin (lists, filters, search, inlines, image previews).
4. **API Testing**: Automated unit + integration API tests with realistic edge-case payloads.
5. **Frontend Testing**: End-to-end browser/DOM verification confirming real data flows (not merely HTTP 200 status codes).
6. **Regression Testing**: Full Django test suite + `tsc && vite build` clean pass across all apps.
7. **Documentation Updates**: Update API/ERD/Runbook docs reflecting any schema or contract changes.
8. **Git Commit**: Clean, atomic commit(s) scoped cleanly to the phase.
9. **Push to Backend Repository**: **Verify `git remote -v` against the explicitly confirmed backend GitHub remote first** (`backend/` currently has no remote attached; confirm exact repo URL before pushing).
10. **Completion Report**: Concise summary of files changed, exact test commands run, results observed, and manual test steps — then pause for client sign-off before the next phase.

> **Strict Rule**: Do not skip tests, combine multiple phases unapproved, alter existing 7 menu / 8 homepage categories, auto-seed unconfirmed cold hoagies, or push/modify code without Phase 0 approval. Every database schema change must follow [DATABASE_MIGRATION_AND_ROLLBACK_STRATEGY.md](file:///c:/Users/dsaiv/OneDrive/Documents/Desktop/personal/HoagyHouseChicago/backend/docs/DATABASE_MIGRATION_AND_ROLLBACK_STRATEGY.md) preserving all existing users, categories, products, coupons, and orders.

---

## 2. Roadmap Overview

| Phase | Title | Scope Summary | Status |
| :---: | :--- | :--- | :---: |
| **Phase 0** | **Comprehensive Audit, Architecture & Documentation** | Repository/screenshot audit, 10 new deep-dive audit docs + updated PRD/Architecture/Plan | **Completed** |
| **Phase 1** | **Media Storage & Organized Upload Pipeline** | `media/` hierarchy (`categories/`, `products/`, `modifiers/`, `homepage/`, `banners/`), Pillow validators, `urls.py` media serving, `ProductImage` gallery inline & previews | **Completed** |
| **Phase 2** | **Dual Categories (8 Homepage vs. 7 Menu) & Homepage CMS (`apps.content`)** | `HomepageHero`, `HomepageAbout`, `HomepageCategoryCard` (all 8 cards), `AnnouncementBanner`, `SiteSettings`, category visibility/order & menu category separation | **Completed** |
| **Phase 3** | **Structured Products, Sizes/Variants & Dynamic Modifier Engine** | Split structured descriptions/highlights, `ProductVariant` sizes (`6"/12"`, `2/3/4pc`, `16oz/32oz`), per-product `ProductModifierGroup` inline on `ProductAdmin`, deprecate `clover_id`, reconcile printed menu items | **Completed** |
| **Phase 4** | **Menu Search Bar, Header Cart Icon & Cart Line Fingerprinting** | Add Menu search input (name/clear/mobile/category filter), add visible Header Cart icon + badge on Homepage & Menu, key cart items by product+variant+modifiers, sync authenticated carts | **Completed** |
| **Phase 5** | **Google OAuth 2.0, JWT AuthContext & Protected Route Guards (Flows A–D)** | Secure `GoogleAuthView` (remove open mock bypass in prod), configure `allauth` Google + `COOP`, wire React `AuthContext`, `LoginPage`/`RegisterPage`, `ProfilePage`, max-3 `SavedAddress`, Flows A/B/C/D | **Completed** |
| **Phase 6** | **Clover Payment Security Remediation & Hosted iFrame SDK Integration** | Enforce `amount_cents == order.total_cents` server-side, disable `mock_token_` bypass in production, integrate Clover Hosted iFrame (`checkout.clover.com` / sandbox SDK) into `CheckoutPage`, verify sandbox charge + idempotency | **Completed** |
| **Phase 7** | **Immutable Order Snapshots, Kitchen Pickup/Delivery Queues & Admin Polish** | `ApplicationOrderItemModifier` immutable snapshots, Pickup vs. Delivery queue views in Jazzmin, Dashboard KPIs, Admin Refund action, KOT verification | **Completed** |
| **Phase 8** | **Comprehensive End-to-End Verification, Regression & Staging Readiness** | Execute complete `END_TO_END_TEST_PLAN.md` matrix (Product, Category, Modifier, Auth, Cart, Order, Payment, Frontend E2E), Nginx/Gunicorn/PostgreSQL media & DB verification, final handover | **Completed** |

---

## 3. Detailed Phase Breakdown (Phases 1 to 8)

### Phase 1: Centralized Media Upload & Storage Pipeline
- **Backend**: Add `Pillow`; create `apps/catalog/validators.py` (max 5 MB, `.jpg`/`.jpeg`/`.png`/`.webp`); mount `static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)` in `config/urls.py`; add `ImageField` on `Category` & `Product` plus `ProductImage` gallery model; migrate existing `public/` assets into `backend/media/` via idempotent management command.
- **Admin**: Add `ProductImageInline` with `image_preview`, replace/remove controls on `ProductAdmin` & `CategoryAdmin`.
- **Frontend**: Update `MenuPage`, `ProductDetailModal`, `CartDrawer`, `CheckoutPage` to render absolute API `img` URLs cleanly without hardcoding `/`.
- **Tests**: Upload, invalid file rejection, replacement, gallery ordering, live browser image rendering.

### Phase 2: Homepage CMS (`apps.content`) & 8 vs. 7 Category Governance
- **Goal**: Keep the **8 Homepage Category Cards** (`FeaturedSection`) and **7 Menu Categories** (`catalog.Category`) completely independent in Django without merging categories or altering the existing 7-category catalog.
- **Backend**: Create `apps.content` models (`SiteSettings`, `HomepageHero`, `HomepageAbout`, `HomepageCategoryCard`, `AnnouncementBanner`); expose `GET /api/catalog/categories/` (7 menu categories) and `GET /api/catalog/homepage-categories/` (8 cards with optional sub-category filter targets such as *Fried Chicken* vs. *Crispy Wings*).
- **Admin**: Register `apps.content` with `list_editable` ordering, visibility toggles, and uploaded image previews.
- **Frontend**: Wire `HomePage`, `FeaturedSection` (all 8 cards dynamically), `Footer`, and `OrderModal` to `/api/content/homepage/` & `/api/catalog/homepage-categories/` with zero visual regression.
- **Tests**: 8 homepage cards vs. 7 menu categories verification, sorting, hiding, non-merge assertion, image updates reflected in browser.

### Phase 3: Structured Descriptions, Variants & Complete Modifier Architecture
- **Backend**: Upgrade `Product` (`short_description`, `description`, `highlights` JSON, `ingredients`, `dietary_notes`, hide obsolete `clover_id` without destructive deletion); add `ProductVariant` (`price_cents`, `is_default`, `is_available`) & `ProductModifierGroup` through-model with `display_order` & per-product required/min/max overrides; add variants & modifiers for the confirmed catalog (multi-size hot sandwiches/fish/drinks, Rice Bowl proteins, Wing/Fish sauces, Drink flavors) while leaving the **14 Cold Hoagy Sandwiches** excluded unless explicitly approved; enforce min/max limits in `PricingEngine` following [DATABASE_MIGRATION_AND_ROLLBACK_STRATEGY.md](file:///c:/Users/dsaiv/OneDrive/Documents/Desktop/personal/HoagyHouseChicago/backend/docs/DATABASE_MIGRATION_AND_ROLLBACK_STRATEGY.md).
- **Admin**: Add `ProductVariantInline`, `ProductModifierInline`, and structured highlight inputs directly on `ProductAdmin`.
- **Frontend**: Update `ProductDetailModal.tsx` to render dynamic `variants` and `modifierGroups` (respecting required badges, radio vs. multi-select, min/max limits, unavailable options, bullet highlights) — eliminating hardcoded sandwich/cooking stubs on drinks and salads.
- **Tests**: Size selection (`$9.99` vs `$14.99`), Rice Bowl protein required validation, 86'd option rejection, price math.

### Phase 4: Menu Search, Visible Header Cart Icon & Cart Line Fingerprinting
- **Backend**: Enhance `/api/catalog/products/?category=...&sub_category=...&search=...` filtering; verify authenticated `Cart` / `CartItem` sync endpoints (`cartLineKey` preserving distinct modifier combinations).
- **Frontend**:
  - Add responsive search input + clear button + empty state to `MenuPage.tsx` working alongside category tabs & pagination.
  - Add visible Cart Icon + live `totalCount` badge to `Header.tsx` across Homepage and Menu (desktop & mobile) opening Cart Drawer / Cart view cleanly without colliding with DoorDash/Uber Eats links.
  - Update `CartContext.tsx` to key lines by `productId + variantId + modifierIds`.
- **Tests**: Cart badge live count, refresh persistence, adding 2 differently customized hoagies, search + category filtering on desktop & mobile.

### Phase 5: Google OAuth 2.0, Customer AuthContext & Flows A–D
- **Backend**: Configure Google OAuth provider & `COOP` header (`same-origin-allow-popups`), expose email login/registration alongside `/api/auth/google/`, restrict `mock_token_` strictly to test runner, enforce `IsAuthenticated` on profile/addresses/checkout-user linking.
- **Frontend**: Build `AuthContext` hydrating from `/api/auth/me/`, integrate Google Sign-In in `LoginPage.tsx` & `RegisterPage.tsx` (preserving minimal UI styling), connect `ProfilePage.tsx` + max-3 `SavedAddress` CRUD, and enforce Route Guards **A, B, C, D**.
- **Tests**: All Auth tests (Google login, Flow A/B/C/D redirects, protected API 401 checks, logout clearing state).

### Phase 6: Clover Payment Security Remediation & Hosted iFrame SDK
- **Backend**: Fix `ProcessChargeView` so `amount_cents` is always enforced from `order.total_cents`; gate mock tokens strictly off in production; verify Clover Sandbox `/v1/charges` reachability with test card token & add admin refund action.
- **Frontend**: Embed official Clover Hosted iFrame (`sdk.js`) in `CheckoutPage.tsx` calling `getPaymentConfig()` & `clover.createToken()`, replacing raw card `<input>` fields cleanly while keeping existing dark/gold container styling.
- **Tests**: Clover sandbox charge success/decline, tampered `amount_cents` defense, duplicate `idempotency_key` replay test.

### Phase 7: Order Snapshots, Dedicated Pickup/Delivery Queues & Kitchen Admin Polish
- **Backend**: Add `ApplicationOrderItemModifier` + `variant_name_snapshot` for immutable order history; add Django Admin proxy views for **Pickup Orders** vs. **Delivery Orders**, dashboard summary metrics, and click-to-call / Google Maps driver links.
- **Frontend**: Connect `OrdersPage.tsx` cleanly to live user/guest orders, add active order status polling, and make 1-click Reorder restore exact variants & modifiers.
- **Tests**: Historical order price immutability after menu price edits, Pickup vs. Delivery filters, KOT receipt audit.

### Phase 8: Comprehensive End-to-End Test Suite, Regression & Production Sign-Off
- Execute full `END_TO_END_TEST_PLAN.md` matrix across Django + React browser tests.
- Verify production `gunicorn.conf.py`, `nginx.conf`, `media/` backup script, and security checklist before go-live.
