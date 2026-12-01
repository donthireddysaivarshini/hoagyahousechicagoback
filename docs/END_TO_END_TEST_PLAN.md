# End-to-End Test Plan — Hoagy House Chicago

## 1. Testing Philosophy & Standards
Every phase implementation must pass **four verification tiers**:
1. **Django Unit & API Integration Tests** (`python manage.py test` across all apps).
2. **Django Admin Manual/Visual Verification** (forms, image uploads/previews, inlines, badges, filters).
3. **Frontend Component & E2E Flow Verification** (verifying DOM state, visual rendering, reload persistence, and live API consumption — never assuming HTTP 200 equals working UI).
4. **Full Regression Suite** before every commit and push.

---

## 2. Comprehensive Test Matrix (Section 12 Minimum Coverage)

### A. Product Management & Media Tests
| Test ID | Scenario | Expected Verification Criteria |
| :--- | :--- | :--- |
| **PROD-01** | Create product via Django Admin | Product persists with category, structured description/highlights, `price_cents`, halal flag, and appears in `GET /api/catalog/products/`. |
| **PROD-02** | Upload, preview & replace product image | Upload `.webp`/`.jpg` in Admin -> thumbnail renders in Admin preview -> served cleanly at `/media/products/...` -> renders on frontend `MenuPage` & `ProductDetailModal`; oversized (`>5MB`) or non-image upload rejected cleanly. |
| **PROD-03** | Edit product pricing & highlights | Updated base price and bullet highlights reflect immediately in API and frontend modal. |
| **PROD-04** | Delete product | Removing product cleans up associations without crashing historical `ApplicationOrderItem` snapshots (which retain `item_name` & `unit_price_cents`). |
| **PROD-05** | Toggle availability ("86-list") | Setting `is_in_stock=False` hides or badges item as Sold Out on frontend and prevents adding/checking out in Cart API. |

### B. Category Tests (Homepage 8 vs. Menu 7)
| Test ID | Scenario | Expected Verification Criteria |
| :--- | :--- | :--- |
| **CAT-01** | Verify exact **8 Homepage Categories** | `GET /api/catalog/homepage-categories/` returns all 8 configured cards in exact `display_order` matching `FeaturedSection.tsx`. |
| **CAT-02** | Verify exact **7 Menu Categories** | `GET /api/catalog/categories/` returns exact menu categories with no unintended merging of *Fried Chicken* and *Crispy Wings* homepage targets. |
| **CAT-03** | Update category image, visibility & order | Uploading new category image & changing sort order updates Homepage/Menu UI dynamically; toggling `is_visible=False` hides it without deleting products. |

### C. Product Variant & Modifier Engine Tests
| Test ID | Scenario | Expected Verification Criteria |
| :--- | :--- | :--- |
| **MOD-01** | Multi-size variant pricing | Selecting `12 Inch` on `Hoagy Italian Beef` charges `$14.99` (not `$9.99`); selecting `3 PC` on `Catfish Fillets` charges `$15.99`. |
| **MOD-02** | Multiple modifier groups per product | Product shows distinct groups (e.g., *Bread [Required]*, *Peppers [Optional]*, *Extras [Optional]*); non-sandwich items (e.g. *Rice Bowl*, *Drinks*) show only their relevant groups. |
| **MOD-03** | Min / Max enforcement | Submitting without required Bread or Protein (or exceeding `max_allowed`) returns HTTP 400 validation error. |
| **MOD-04** | Add-on pricing math | Base + Brioche (`+$0.75`) + Extra Philly Meat (`+$3.50`) computes exact integer cents subtotal & 10.25% Chicago tax. |
| **MOD-05** | Unavailable modifier ("86" option) | Disabling *Hot Giardiniera* prevents selection in UI and rejects stale cart submissions containing that modifier ID. |
| **MOD-06** | Order price snapshot immutability | Changing a modifier or product price after an order is placed leaves existing `ApplicationOrderItemModifier` & order totals completely unchanged. |

### D. Authentication & Route Guard Tests
| Test ID | Scenario | Expected Verification Criteria |
| :--- | :--- | :--- |
| **AUTH-01** | Google OAuth Sign-In (new & existing customer) | Valid Google token creates/links `CustomUser`, sets JWT + `AuthContext`, reconciles historical guest orders by email. |
| **AUTH-02** | Flow A: Unauthenticated user -> Account | Opening `#profile` while logged out automatically redirects to `/auth` (`LoginPage`) and preserves intended destination. |
| **AUTH-03** | Flow B: Successful Login redirect | After Google login, user lands on originally requested destination (e.g. `#profile` or `#checkout`) or Account page. |
| **AUTH-04** | Flow C: Authenticated user -> Login/Signup | Opening `#login` or `#register` while signed in redirects immediately to Account (`#profile`). |
| **AUTH-05** | Flow D: Logout | Clicking Sign Out calls `/api/auth/logout/`, clears tokens/`AuthContext`, returns to Storefront Home, and re-protects `/profile` & `/api/auth/addresses/`. |
| **AUTH-06** | Protected API authorization | Unauthenticated `GET/POST /api/auth/addresses/` and `PATCH /api/auth/profile/` return HTTP `401 Unauthorized`. |

### E. Cart, Coupon & Geo-Delivery Tests
| Test ID | Scenario | Expected Verification Criteria |
| :--- | :--- | :--- |
| **CART-01** | Cart icon visibility & live badge | Cart icon + count badge visible in Header on both **Homepage** and **Menu** (desktop & mobile); increments/decrements immediately when items change; persists across reload. |
| **CART-02** | Distinct customized lines | Adding 2 customized versions of the same hoagy with different modifiers creates 2 separate line items with independent quantities. |
| **CART-03** | Coupon rules (`WELCOME10`, `HOAGY5`) | Validates active status, expiry, usage limits, and minimum subtotal before computing tax. |
| **CART-04** | 3-mile Chicago geo-boundary | South Shore (`60649`, ~1.1 mi) passes with `$3.99` fee; Chicago Loop (`60601`, ~9 mi) rejected with HTTP 400 `OUT_OF_DELIVERY_ZONE` & displayed cleanly in UI. |

### F. Order Lifecycle & Clover Sandbox Payment Tests
| Test ID | Scenario | Expected Verification Criteria |
| :--- | :--- | :--- |
| **PAY-01** | Clover Hosted iFrame tokenization | Card input inside Clover iFrame yields single-use token; raw PAN/CVV never present in network payload to Django. |
| **PAY-02** | Server-enforced charge amount & sandbox charge | Tampered client `amount_cents` ignored; Django charges verified `order.total_cents` via Clover Sandbox; Order -> `CONFIRMED` / `PAID`. |
| **PAY-03** | Declined card & duplicate prevention | Declined card marks payment `FAILED` and surfaces readable error; repeating same `idempotency_key` replays result without double-billing. |
| **ORD-01** | Order fulfillment FSM & KOT | Admin updates order `CONFIRMED -> PREPARING -> READY_FOR_PICKUP / OUT_FOR_DELIVERY -> COMPLETED`; KOT receipt renders accurate items, modifiers, and `"100% PORK FREE"` footer; `OrdersPage` reflects updated status. |

### G. End-to-End Frontend Integration Flow
1. Homepage hero -> click **Explore Menu** or any of **8 Homepage Category Cards**.
2. Search `"Philly"` on Menu -> verify matching results + category filter + clear search.
3. Click `Hoagy Italian Beef` -> pick size (`12 Inch`), bread (`Garlic Brioche`), peppers (`Hot Giardiniera`) -> **Add to Basket** -> verify Header Cart Badge increments (`1`).
4. Reload browser -> verify Cart badge & items persist -> click Cart icon -> **Proceed to Checkout**.
5. Test Delivery out-of-zone rejection (`60601`), switch to valid `60649` (or Pickup), apply `WELCOME10`, pay via Clover Sandbox -> verify **Order Confirmation (`HH-YYMM-XXXX`)** -> inspect live order in **My Orders** and **Django Kitchen Console**.
