# Frontend Functional Gap Analysis — Hoagy House Chicago

## 1. Objective
Identifies every functional gap between the existing React SPA (`HoagyHouseChicago/src/`), the client's functional requirements, the 2-page printed Hoagy House Chicago menu PDF, and the Django backend APIs — while preserving the approved visual dark/gold design language.

---

## 2. Critical Functional Gaps Identified

### Gap 1: Missing Visible Cart Icon on Homepage & Menu Header (Section 9)
- **Current State (`Header.tsx` lines 110–137)**:
  - The top-right header displays an icon that looks like a shopping cart SVG inside `.site-header__order-btn`, labelled **"Order Online"** / **"Order"**, which calls `onOpenOrderModal()` (opening a modal linking externally to DoorDash / Uber Eats / Phone) instead of opening the site cart or showing how many items are in the customer's basket.
  - Meanwhile, the actual cart button displaying `totalCount` only lives inside `FullScreenNavMenu.tsx` (hidden behind the hamburger menu drawer!).
  - Furthermore, the Menu page has no dedicated visible Cart button/badge in the header.
- **Required Fix**:
  - Keep existing DoorDash/Uber Eats ordering modal triggers cleanly accessible (`Order Now` hero CTA, footer buttons), and expose a **responsive Cart Icon Button with live `totalCount` badge** directly in `Header.tsx` (`site-header__right`) visible on **Homepage, Menu, Contact, and customer pages**!
  - Clicking it opens `CartDrawer` (or dedicated Cart view), updating dynamically from `CartContext` across add/remove/quantity changes and page reloads (`localStorage` + API cart sync for logged-in customers).

### Gap 2: Missing Menu Search Bar (Section 7)
- **Current State (`MenuPage.tsx`)**:
  - Renders Category Sidebar (7 categories) + Product Grid + Pagination (`12 / 24 / 48 per page`).
  - Contains **zero search input** despite `backend/apps/catalog/views.py` (`ProductListView`) already supporting `?search=` across `name`, `details`, and `sub_category`.
- **Required Fix**:
  - Add a sleek dark/gold search bar at the top of `.menu-content` in `MenuPage.tsx` (matching existing input styling in `customer-pages.css` / `main-menu.css`) with instant search-by-name, clear (`×`) button, mobile/desktop responsiveness, clean empty-search state with reset button, and combined filtering with active category (`?category=...&search=...`).
  - **Architectural Recommendation (Search Strategy)**: Given the catalog size (~80–100 items), support **hybrid search**: call `GET /api/catalog/products/?category=...&search=...` (debounced 250ms) when connected to Django so sold-out status stays authoritative, with instant client-side filter fallback across already-loaded items.

### Gap 3: Homepage (8 Cards) vs. Menu (7 Categories) Disconnection (Section 6)
- **Current State**:
  - `FeaturedSection.tsx` defines 8 visual poster cards (`HOT SANDWICHES`, `SMASH BURGERS`, `FRIED CHICKEN`, `CRISPY SEAFOOD`, `RICE BOWLS`, `CRISPY WINGS`, `CRISPY FRIES`, `THICK SHAKES`).
  - Both `FRIED CHICKEN` (#3) and `CRISPY WINGS` (#6) navigate to `"chicken"` (`Chicken & Wings`), erasing the distinction between Fried Chicken and Wings!
  - Homepage card titles, images, and visibility are 100% hardcoded (`CATEGORY_CARDS`), not driven by Django.

### Gap 4: Product Customization Modal Is Hardcoded & Missing Variants (Sections 3 & 4)
- **Current State (`ProductDetailModal.tsx`)**:
  - Ignores `modifierGroups` returned by Django!
  - Hardcodes *Bread / Peppers / Extras* only when `category === "sandwiches" || category === "burgers"` (wrongly showing Pita/French Roll bread selector on `Hoagy Gyros Dinner` or `Hoagy Hot Dog`!).
  - Shows a generic static stub (*"Fresh Made to Order / Packed Hot & Fresh"*) on **all other items**, including bottled soda (`Aquafina Water`, `Can Pop`), `Rice Bowl` (cannot choose Chicken, Steak, or Gyro!), `Chicken Wings` (no sauce choice), and `Fish Dinners` (no Tartar/Lemon Pepper choice).
  - Multi-size items (`Hoagy Italian Beef REG/12"`, `Hoagy Jim Shoe 6"/12"`, `Catfish Fillets 2/3/4 pc`, `Fountain Drink 16oz/32oz`, `Slushie 2 sizes`) have **no variant selector** — only the cheapest base price can ever be added to cart.
  - `CartContext.tsx` keys cart items solely by `item.id`, merging/losing distinct custom modifier selections if two customized versions of the same hoagy are added.

### Gap 5: Printed Menu Coverage Missing 14 Deli "Hoagy Sandwiches"
- Printed menu PDF Page 2 contains a full **"Hoagy Sandwich"** section (14 cold/deli sub sandwiches in `6 inch` and `12 inch`, including `Hoagy Sub`, `Hoagy Turkey`, `Hoagy Ham`, `Hoagy Salami`, `Hoagy Roast Beef`, `Hoagy Combo`, `Hoagy Pastrami`, `Hoagy Tuna`, `Hoagy Chicken Breast`, `Hoagy Gyros`, `Hoagy Steak`, `Hoagy BBQ`, `Hoagy Veggie`, `Super Hoagy`) that were never imported into `items.json` or Django `db.sqlite3`. *(Confirm with client in Phase 0 review whether to seed all 14 items into Menu & DB!)*

### Gap 6: Non-Functional Authentication, Profile, Protected Routes & Fake Payment Fields (Sections 8 & 10)
- `LoginPage.tsx` and `RegisterPage.tsx` execute `setTimeout` mocks instead of calling Django `/api/auth/google/` or JWT login/signup.
- Unauthenticated users visiting `#profile` (`ProfilePage.tsx`) see hardcoded `"Alex Morgan"` instead of redirecting to Login (Flow A). Logged-in users visiting `#auth` are not redirected to Account (Flow C).
- `CheckoutPage.tsx` renders plain `<input>` card boxes instead of Clover Hosted iFrame SDK (`checkout.clover.com`).

### Gap 7: Hardcoded Assets & Admin Dashboard Placeholders
- Images load via `/images/...` and `/products/...` from static frontend `public/` rather than centralized Django `MEDIA_URL` URLs.
- React `AdminDashboard.tsx` displays static placeholder cards with no functionality (superseded by Jazzmin Django Admin at `/admin/`).
