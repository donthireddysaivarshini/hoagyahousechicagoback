# Admin Panel Requirements & Workflow Design — Hoagy House Chicago

## 1. Current Admin Audit (`http://127.0.0.1:8001/admin/`)
Inspecting the attached `ProductAdmin` screenshot (`media_1796140629381_21c6fb31.png`) and existing `admin.py` modules across `authentication`, `catalog`, `cart`, `orders`, and `payments`:
- **Strengths Already Built**:
  - `django-jazzmin` 3.0.5 dark theme (`darkly` + `accent-warning` gold/amber accents matching Hoagy House brand).
  - Top bar quick links to **Live Kitchen Orders** and **Menu Catalog**.
  - Inline 1-click **"86-list"** toggles (`is_in_stock`, `is_popular`, `sort_order`) on `ProductAdmin` list view + bulk actions.
  - `ApplicationOrderAdmin` renders colored fulfillment/status/payment badges, 80mm KOT ticket preview, and bulk kitchen transitions (`CONFIRMED -> PREPARING -> READY -> COMPLETED`).
- **Critical Deficiencies Discovered**:
  1. **No Image Upload or Preview**: `ProductAdmin` and `CategoryAdmin` expose text fields (`img`, `icon`) instead of file upload widgets and image previews.
  2. **No Modifier Configuration on Product Screen**: `ProductAdmin` has NO inline for `ModifierGroup` or `ProductVariant`; managers must leave the Product edit page to attach Bread, Peppers, or Sauces.
  3. **No Homepage / Content Module**: Store managers have zero ability to edit Homepage hero text/images, the 8 Homepage category cards, promotional banners, store hours, or DoorDash/UberEats links.
  4. **No Store Pickup vs Delivery Dedicated Views**: Kitchen & dispatch staff cannot click straight into *"Active Pickup Queue"* vs *"Active Delivery Queue"* without manually clicking filters.
  5. **Unused `clover_id` clutter** on Product/Category/Modifier forms, plus raw `price_cents` (`999`) instead of clear currency editing or synchronized price display.

---

## 2. Recommendation: Enhanced Django Admin (Jazzmin) vs. Custom React Admin
**Decision: Standardize on Customized Django Admin + Jazzmin** (reusing patterns from `Shruthi's Choice`).
Why?
- Built-in Django RBAC (`is_staff` for kitchen line staff vs `is_superuser` for store owner), audit history (`History` button visible in screenshot), search, filters, pagination (`list_per_page`), and inline formsets out of the box.
- Avoids maintaining a duplicate React admin dashboard (`HoagyHouseChicago/src/pages/admin/AdminDashboard.tsx` is currently just 3 empty placeholder cards!).
- Keeps the staff portal isolated, battle-tested, and fast on kitchen tablets.

---

## 3. Target Module-by-Module Administration Workflow

| Admin Section | Models / Views Managed | Required Search, Filter, Sort & Workflow Capabilities |
| :--- | :--- | :--- |
| **Dashboard KPIs** | Custom Jazzmin Index (`admin/index.html` override) | Show **Today's Orders Count**, **Pending Kitchen Tickets**, **Today's Revenue ($)**, **86'd Items Count**, and quick links to **Pickup Queue** / **Delivery Queue**. |
| **Homepage & Storefront** | `HomepageHero`, `HomepageAbout`, `HomepageCategoryCard` (8 cards), `AnnouncementBanner`, `SiteSettings` | Upload Hero/Banner/Category images with live thumbnail preview; edit headings, store hours, phone, DoorDash/Uber Eats links; reorder the **8 Homepage Category Cards** via `list_editable = ('display_order', 'is_visible')`. |
| **Menu Categories** | `Category` (7 Menu Categories) | Upload category icon image w/ preview; toggle `show_on_menu`, `is_active`; edit `sort_order`; show in-stock item count. Hide obsolete `clover_id`. |
| **Products** | `Product` + inlines: `ProductImageInline`, `ProductVariantInline`, `ProductModifierInline` | Upload main image + multi-image gallery with thumbnail previews (`TabularInline`); manage Sizes/Pieces (`6"/12"`, `2/3/4pc`, `16oz/32oz`) inline; attach Modifier Groups directly on Product screen; structured description + bullet highlights editor; 1-click `is_in_stock` (86), `is_popular`, `is_halal_certified`. Filter by Category, Stock, Popular, Halal, Price. |
| **Modifier Groups & Options** | `ModifierGroup` + `ModifierOptionInline`, `ModifierOption` | Reusable template builder with inline options (`name`, `price_cents`, `is_default`, `is_available`, `sort_order`). Instant 86 toggle on individual toppings (e.g. *Out of Hot Giardiniera*). |
| **Coupons & Promotions** | `Coupon` | Search by code; filter by `is_active`, `discount_type`; view usage counter (`times_used / usage_limit`); quick-toggle active checkbox. |
| **Customers & Saved Addresses** | `CustomUser`, `SavedAddress` | Search by email, full name, phone; inline view of customer's up to 3 saved addresses and order count/history; separate staff vs customer filters. |
| **Carts (Diagnostics)** | `Cart`, `CartItem` | Read-only inspection of active/abandoned carts with selected modifiers and customer email. |
| **Orders, Pickup & Delivery Queues** | `ApplicationOrder` + Proxy Admin Views (`PickupOrderProxy`, `DeliveryOrderProxy`) | Dedicated sidebar links: **All Orders**, **Live Pickup Orders** (`fulfillment_type='PICKUP'`), **Live Delivery Orders** (`fulfillment_type='DELIVERY'`). Search by `order_number`, phone, email. Printable 80mm KOT ticket, click-to-call phone link, Google Maps link for delivery driver, bulk FSM state actions. |
| **Payments** | `PaymentAttempt` | Read-only financial audit log showing Clover Charge ID, Order Number, Card Brand/Last 4, Status, Idempotency Key, Date filter. |
