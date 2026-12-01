# 03. Product Requirements Document (PRD)

## 1. Document Control
- **Product Name**: Hoagy House Chicago Online Ordering & Kitchen Operations Platform
- **Version**: 1.1.0 (Updated after Comprehensive Audit)
- **Status**: Phase 0 Audit Complete — Pending Client Approval
- **Author**: Lead Full-Stack & Restaurant Architecture Engineering Team

---

## 2. Problem Statement & User Personas

### 2.1 Problem Statement
Hoagy House Chicago operates a thriving local restaurant on Chicago's South Side. However, relying on third-party aggregators (DoorDash, Uber Eats) deprives the business of 20%–30% in margin fees, obscures direct customer relationships, and limits menu customization accuracy. Hoagy House requires a high-performance, branded digital ordering platform with real-time food customization, precise 3-mile delivery radius enforcement, Clover payment settlement, and an integrated kitchen management system.

### 2.2 Target Personas

#### Persona 1: Marcus — The Carryout Regular
- **Background**: Neighborhood resident, orders dinner 2–3 times a week after work.
- **Goals**: Order a Chicago Sweet Steak with extra cheese and hot giardiniera on his phone in under 60 seconds; pick it up hot at 7116 S Yates Blvd without waiting in line.
- **Key Pain Point**: Annoyed by complex signups or clunky interfaces that make selecting bread and peppers tedious.

#### Persona 2: Elena — The Halal / No-Pork Delivery Customer
- **Background**: Lives 2.2 miles away in Hyde Park; strictly eats halal / no-pork beef and turkey.
- **Goals**: Verified no-pork hoagies and wings delivered directly to her home with reliable arrival estimates and clear card billing.
- **Key Pain Point**: Anxious about hidden pork ingredients or delivery drivers canceling because the restaurant is too far.

#### Persona 3: Chef / Store Manager Tariq — Kitchen Operator
- **Background**: Manages the grill and prep line during high-volume rushes.
- **Goals**: Receives crystal-clear digital tickets specifying exact sandwich modifiers; easily toggles an ingredient "86" (out of stock) when the kitchen runs low on pita or turkey bacon.
- **Key Pain Point**: Misread handwritten paper tickets resulting in remade sandwiches and food waste.

---

## 3. Functional Requirements (FR)

### FR-01: Product Catalog & Category Discovery
- **FR-01.1**: The system must provide public read access to all active menu categories sorted by `display_order`.
- **FR-01.2**: Each product must include name, slug, description, base price, image URL, category association, and an `is_available` boolean.
- **FR-01.3**: When an item is marked out of stock (`is_available = False`), the frontend must display an "86'd / Sold Out" badge and disable Add to Cart.

### FR-02: Food Customization & Modifier Engine
- **FR-02.1**: Products may be associated with zero or more `ModifierGroup`s (e.g., Bread Selection, Peppers, Protein Add-ons).
- **FR-02.2**: Each group must enforce selection rules: `is_required`, `min_required` (e.g., 1 for Bread), and `max_allowed` (e.g., 1 for single-choice bread, 5 for extras).
- **FR-02.3**: `ModifierOption` items can have an additional price (`price_cents` / `additional_price`) that adds directly to the base price.
- **FR-02.4**: The backend must recalculate all modifier prices during cart validation; the frontend price cannot be trusted.

### FR-03: Cart Calculation & Chicago Tax Compliance
- **FR-03.1**: The system must provide a calculation endpoint (`/api/cart/calculate/`) accepting items, quantities, and modifier IDs.
- **FR-03.2**: Subtotal is computed as: $\sum (\text{Base Price} + \sum \text{Modifier Prices}) \times \text{Quantity}$.
- **FR-03.3**: The system must apply the statutory **10.25% Chicago Municipal Restaurant Tax** to the subtotal.
- **FR-03.4**: For delivery orders, a fixed `$3.99` delivery fee is applied. For pickup orders, the delivery fee is `$0.00`.
- **FR-03.5**: The system validates optional promotional coupon codes and deducts the appropriate discount before tax calculation.

### FR-04: Delivery Boundary Enforcement (3.0-Mile Radius)
- **FR-04.1**: Restaurant origin coordinate is fixed at: `Latitude 41.7656° N, Longitude -87.5663° W` (7116 S Yates Blvd, Chicago, IL 60649).
- **FR-04.2**: For all delivery orders, the customer's delivery address must be geocoded and validated.
- **FR-04.3**: If the calculated distance exceeds **3.0 miles**, the system must reject the delivery order with HTTP 400 and an informative error: *"We currently deliver within 3.0 miles of 7116 S Yates Blvd. Please choose In-Store Pickup or enter an address within our delivery zone."*

### FR-05: Customer Authentication & Profiles
- **FR-05.1**: Support Google One-Tap / Social Login via Google OAuth 2.0.
- **FR-05.2**: Generate secure JWT access and refresh tokens upon successful authentication.
- **FR-05.3**: Authenticated customers may save up to 3 delivery addresses with custom delivery notes (e.g., "Apt 3B, ring buzzer").
- **FR-05.4**: Support guest checkout without forcing account creation; guest orders require full name, phone number, and email.

### FR-06: Clover Payment Processing (Decoupled Adapter)
- **FR-06.1**: Support client-side card tokenization using Clover's Hosted iFrame SDK, ensuring raw PAN/CVV never touches the server.
- **FR-06.2**: The backend receives a temporary `clover_token` and executes the transaction via Clover's SCL Charges API (`POST /v1/charges`).
- **FR-06.3**: Enforce idempotency using an `idempotency_key` per checkout attempt to prevent double-charging.
- **FR-06.4**: If the charge succeeds, record the payment transaction and transition the order state to `CONFIRMED`. If the charge fails, return a clear error code (e.g., `card_declined`, `insufficient_funds`).

### FR-07: Order Lifecycle & Kitchen Management
- **FR-07.1**: Every order receives a unique, human-friendly order identifier formatted as `HH-YYMM-XXXX` (e.g., `HH-2610-A9C3`).
- **FR-07.2**: State machine transitions:
  - `RECEIVED` -> `CONFIRMED` -> `PREPARING` -> `READY_FOR_PICKUP` / `OUT_FOR_DELIVERY` -> `COMPLETED` (or `CANCELLED`).
- **FR-07.3**: Django Admin / Kitchen Console allows store staff to view orders in real-time, separate Pickup vs. Delivery queues, filter by status, inspect KOT tickets, and update prep states with a single click.

### FR-08: Centralized Media Uploads & Admin Previews
- **FR-08.1**: Django Admin must provide `ImageField` upload, live thumbnail preview, image replacement, removal, and multi-image gallery (`ProductImage`) under `media/` (`categories/`, `products/`, `modifiers/`, `homepage/`, `banners/`).
- **FR-08.2**: Enforce strict file extension (`.jpg`, `.jpeg`, `.png`, `.webp`) and size limits ($\le 5\text{ MB}$).
- **FR-08.3**: Frontend must render image URLs dynamically from backend API responses rather than hardcoded frontend paths.

### FR-09: Product Variants, Reusable Modifier Groups & Order Price Snapshots
- **FR-09.1**: Products must support explicit Size/Piece variants (`ProductVariant`: e.g., `6" / 12"`, `2 / 3 / 4 PC`, `16 oz / 32 oz`) alongside reusable `ModifierGroup`s (Bread, Protein, Cheese, Peppers, Sauces, Flavors, Extras) with per-product attachments.
- **FR-09.2**: Cart line items must be keyed by product + variant + sorted modifier selection so two differently customized versions of the same item do not overwrite each other.
- **FR-09.3**: Historical order items must snapshot option group names, option names, variant names, and unit/option cents in immutable database columns (`ApplicationOrderItemModifier`).
- **FR-09.4**: Products must support structured descriptions (`short_description`, `description`, `highlights` bullets, `ingredients`, dietary flags) rendered cleanly by `ProductDetailModal`.

### FR-10: Dual Homepage (8) vs. Menu (7) Category Governance & Homepage Content
- **FR-10.1**: Django must independently manage the **8 Homepage Category Cards** (`FeaturedSection`) and the **Menu Page Categories** without unintended category merging (e.g., *Fried Chicken* vs. *Crispy Wings* homepage targets).
- **FR-10.2**: Homepage hero, about section, promotional banners, store hours, and delivery partner links must be manageable via `apps.content` in Django Admin.

### FR-11: Menu Product Search
- **FR-11.1**: Menu page must provide a responsive mobile/desktop search bar searching products by name, working seamlessly alongside category filtering, clear-search actions, and empty-result feedback.

### FR-12: Header Cart Icon & Protected Authentication Navigation (Flows A–D)
- **FR-12.1**: A responsive Cart Icon with live item count badge must be visible in the Header on both Homepage and Menu pages, persisting state across refreshes.
- **FR-12.2**: Enforce navigation guards: (A) Unauthenticated Account access -> Login; (B) Login success -> Account or original destination; (C) Authenticated Login/Signup access -> Account; (D) Logout -> Clear auth state & return to public storefront.
- **FR-12.3**: Payment endpoint (`POST /api/payments/charge/`) must derive charge `amount_cents` strictly from the verified server `ApplicationOrder.total_cents` and disable local mock payment shortcuts in production.

---

## 4. Non-Functional Requirements (NFR)

### NFR-01: Security & Compliance
- **PCI DSS SAQ-A**: Zero cardholder data (PAN, CVV, PIN) enters or traverses the Hoagy House servers or database.
- **Data Protection**: Passwords (for staff) hashed with Argon2/PBKDF2; API communication strictly over HTTPS/TLS 1.3.
- **CORS / CSRF**: Strict CORS origin whitelisting matching the production domain; CSRF token validation on session endpoints.

### NFR-02: Performance & Scalability
- **API Latency**: Menu reading and cart calculation endpoints must respond in $\le 150\text{ ms}$ at 95th percentile.
- **Throughput**: Architecture capable of handling peak rush hour load (100+ concurrent menu browsers and 20 checkouts/minute) on modest hardware.

### NFR-03: Reliability & Availability
- Database transactions (`@transaction.atomic`) must encapsulate order creation and inventory updates to prevent partial state corruption.
- Payment gateway failures must fail gracefully without leaving orphaned unfulfilled orders.

---

## 5. Acceptance Criteria Matrix
| Requirement | Validation Method | Pass Criteria |
| :--- | :--- | :--- |
| **Catalog API** | `GET /api/catalog/products/` | Returns JSON of active products, categories, and modifier groups in $< 100\text{ ms}$. |
| **3-Mile Delivery Gate** | `POST /api/cart/calculate/` with address 3.5 miles away | Returns HTTP 400 with `out_of_delivery_zone` code. |
| **3-Mile Delivery Gate** | `POST /api/cart/calculate/` with address 1.8 miles away | Returns HTTP 200 with `$3.99` delivery fee and accurate tax. |
| **Pork-Free Policy** | Menu & Allergen Audit | Zero pork-related products or references across entire database. |
| **Clover Charge** | `POST /api/payments/charge/` with valid token | Submits to Clover Sandbox, returns HTTP 200, creates `PaymentTransaction` record. |
| **Duplicate Submit** | Repeat charge with same idempotency key | Detects existing transaction; does not bill customer card twice. |
