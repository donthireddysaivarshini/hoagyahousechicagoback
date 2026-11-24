# 02. Existing Project Audit & Reference Analysis

## 1. Executive Summary
This document provides a comprehensive technical audit of three interconnected codebases:
1. **Hoagy House Frontend (`HoagyHouseChicago/`)**: The active customer-facing React + Vite application.
2. **Hoagy House Backend (`backend/`)**: The initial Django 5.x backend scaffold.
3. **Reference Project (`reference_projects/shruthis-backend/` & `shruthis-choice-studio/`)**: The reference Django e-commerce platform utilized to extract proven architectural patterns (Google OAuth, custom user models, address handling, non-sequential order numbering, Jazzmin admin) while strictly excluding domain-irrelevant fashion apparel logic.

---

## 2. Hoagy House Frontend Audit (`HoagyHouseChicago/`)

### 2.1 File Tree & Structure
```
HoagyHouseChicago/
├── src/
│   ├── components/
│   │   ├── auth/ (AuthModal.tsx, GoogleAuthButton.tsx, UserMenu.tsx)
│   │   ├── checkout/ (CheckoutPage.tsx, OrderConfirmationModal.tsx)
│   │   ├── layout/ (Header.tsx, Footer.tsx, Navigation.tsx)
│   │   ├── menu/ (CategoryFilter.tsx, ProductCard.tsx, ProductDetailModal.tsx, CartSidebar.tsx)
│   │   └── home/ (HeroSection.tsx, BrandStory.tsx, LocationHours.tsx)
│   ├── data/
│   │   ├── categories.json (8 distinct categories)
│   │   └── items.json (85 food and beverage items)
│   ├── context/ (CartContext.tsx, AuthContext.tsx)
│   ├── services/ (api.ts)
│   ├── types/ (index.ts)
│   └── App.tsx, main.tsx, index.css
```

### 2.2 Menu Catalog & Category Model
The frontend defines 8 core categories:
1. `all` (Aggregated view)
2. `sandwiches` (Famous Chicago Sweet Steak, Philly Cheesesteak, Turkey Hoagie, Italian Beef Style, Gym Shoe)
3. `burgers` (Single/Double Angus Beef Burgers, Turkey Burgers)
4. `chicken` (Crispy Tenders, Halal Wings, Whole Wings, Buffalo/Mild Sauce)
5. `fish` (Catfish Fillet, Crispy Perch, Jumbo Fried Shrimp)
6. `bowls-salads` (Philly Bowls, Crispy Chicken Salads, Garden Salads)
7. `sides-extras` (Shoestring Fries, Cheese Fries, Onion Rings, Okra, Pizza Puffs)
8. `beverages` (Chicago Canned Sodas, Bottled Teas, Mystic Lemonades)

### 2.3 Product Modifiers & Options in Frontend (`ProductDetailModal.tsx`)
The frontend modal implementation demonstrates the exact business requirements for food customization:
- **Bread Selection** (Single select, required for Sandwiches/Burgers):
  - *French Hoagy Roll* (+$0.00)
  - *Warm Pita* (+$0.00)
  - *Toasted Garlic Brioche* (+$0.75)
- **Peppers Selection** (Multi-select, optional):
  - *Sweet Peppers* (+$0.00)
  - *Hot Giardiniera* (+$0.00)
  - *Grilled Jalapeños* (+$0.00)
- **Extras / Add-ons** (Multi-select, optional with incremental pricing):
  - *Provolone Cheese* (+$1.00)
  - *Melted Cheddar* (+$1.00)
  - *Extra Angus Patty* (+$3.50)
  - *Extra Philly Meat* (+$3.50)
- **Sauce & Side Selection** (For Chicken/Fish):
  - Default sauce: *House Mild BBQ*
  - Default side: *Golden Shoestring Fries*

### 2.4 Checkout & Pricing Mechanics (`CheckoutPage.tsx`)
- **Fulfillment Switch**: `PICKUP` vs `DELIVERY`.
- **Tax Calculation**: Strict **10.25%** Chicago food & beverage municipal tax (`subtotal * 0.1025`).
- **Delivery Fee**: Fixed `$3.99` applied exclusively when `fulfillment === 'DELIVERY'`.
- **Address Validation**: Requires street address, city, state, and Chicago ZIP code (targeted to `60649` and adjacent neighborhoods).
- **Payment Method**: Card via Clover Tokenization iFrame or simulation fallback.

### 2.5 Frontend API Service Expectations (`src/services/api.ts`)
The frontend expects a clean REST contract:
- `GET /catalog/categories/`
- `GET /catalog/products/?category={slug}`
- `POST /cart/calculate/` (Validates inventory, modifiers, coupons, tax, delivery fee)
- `POST /cart/checkout-order/` (Creates pending order record)
- `GET /payments/config/` (Provides Clover public key and environment)
- `POST /payments/charge/` (Executes Clover charge with tokenized payment)
- `GET /orders/{order_number}/` (Retrieves order status timeline)
- `POST /auth/google/` (Exchanges Google OAuth access token for JWTs)
- `GET /auth/me/` (Current customer profile and order history)

---

## 3. Hoagy House Backend Audit (`backend/`)

### 3.1 Existing State
- **Framework**: Django 5.x initialized with `apps/authentication`, `apps/cart`, `apps/catalog`, `apps/orders`, `apps/payments`.
- **Database**: SQLite (`backend/db.sqlite3`) seeded with 7 initial categories and 80 products matching `items.json`.
- **Clover Connectivity**: Verified live sandbox merchant connectivity:
  - Merchant ID: `RBTV5BG94XV61` ("Hoagy House Test")
  - Environment: `scl-sandbox.clover.com`
  - Successful API verification: Merchant data, catalog, orders, and payment charges respond with HTTP 200.
- **Identified Gaps to Address**:
  - Missing dynamic `ModifierGroup` and `ModifierOption` relational models (currently modifiers are semi-static or stored as text strings).
  - Missing server-side 3-mile delivery radius calculation engine.
  - Missing Google OAuth social login pipeline (`allauth`/`dj-rest-auth`).
  - Missing clean separation between payment transaction records and kitchen order fulfillment states.
  - Missing Jazzmin administration dashboard styling.

---

## 4. Shruthi's Choice Reference Project Audit

### 4.1 Reusable Architectural Patterns
From `reference_projects/shruthis-backend/`:
1. **Custom User Model (`accounts.models.CustomUser`)**:
   - Subclasses `AbstractBaseUser` and `PermissionsMixin`.
   - Uses `email` as the primary unique identifier (`USERNAME_FIELD = 'email'`) with no username requirement.
   - Includes `google_sub`, `phone_number`, `is_staff`, `is_active`, `date_joined`.
   - Clean, lightweight, and perfect for QSR customers.
2. **Google OAuth 2.0 Integration (`apps/accounts/views.py`)**:
   - Employs `dj_rest_auth.registration.views.SocialLoginView` coupled with `allauth.socialaccount.providers.google.views.GoogleOAuth2Adapter`.
   - Accepts frontend Google access token, validates with Google APIs, gets or creates `CustomUser`, issues JWT tokens (SimpleJWT).
3. **Saved Customer Addresses (`accounts.models.SavedAddress`)**:
   - One-to-many relationship with `CustomUser`.
   - Enforces a reasonable limit (e.g., maximum 3 saved addresses per user).
   - Flags `is_default` address for quick 1-tap checkout.
4. **Non-Sequential Order Number Generator (`orders.utils.generate_order_number`)**:
   - Generates format `HH-YYMM-XXXX` (e.g. `HH-2610-8F92`).
   - Uses unambiguous characters (`23456789ABCDEFGHJKLMNPQRSTUVWXYZ`), excluding confusing characters (`0`, `O`, `1`, `I`).
   - Guarantees uniqueness, prevents competitors from enumerating order volume, and makes phone/counter order lookups easy.
5. **Admin Portal Theme (`django-jazzmin`)**:
   - Dark-mode configured admin UI with customized icons, ordering, and quick search filters.

### 4.2 Non-Reusable / Discarded Components
- **Fashion Sizing & Apparel Matrix**: Shruthi's Choice models apparel attributes (`size_eu`, `fabric`, `sleeve_type`, `wash_care`, `color_hex`). These must be completely discarded in favor of food modifiers (Bread, Peppers, Doneness, Sauces, Proteins).
- **Inventory SKU Matrix**: Complex multi-variant physical inventory tracking across warehouse racks is replaced by restaurant **"86-list"** (ingredient/item out-of-stock boolean toggles).
- **Multi-currency / International Shipping**: Replaced with local Chicago sales tax (10.25%) and localized 3-mile delivery dispatch.
