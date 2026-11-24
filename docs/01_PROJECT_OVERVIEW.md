# 01. Project Overview & Business Context

## 1. Executive Summary
**Hoagy House Chicago** is an iconic quick-service restaurant (QSR) specializing in South Side Chicago culinary staples—specifically authentic Chicago sweet steaks, premium hoagies, Philly cheesesteaks, wings, and seafood. Operating out of its flagship location at **7116 S Yates Blvd, Chicago, IL 60649** (South Shore neighborhood), Hoagy House adheres strictly to a **100% Halal / No-Pork** menu policy (all beef and turkey).

This project encompasses the full digital transformation of Hoagy House:
1. **Frontend Experience**: An existing high-performance, dark-themed React + Vite + TypeScript web application engineered for frictionless mobile ordering, category discovery, dynamic food item customization, and checkout.
2. **Backend Engine**: A custom, robust Django + Django REST Framework (DRF) backend system providing comprehensive product catalog management, item modifier configuration (bread, peppers, proteins, sauces), real-time cart pricing, Chicago municipal tax compliance (10.25%), localized 3-mile delivery boundary enforcement, guest and authenticated customer profiles (Google OAuth), automated order lifecycle management, and a custom kitchen/staff administration dashboard.
3. **Payment Infrastructure**: Seamless, PCI-compliant online card payment execution powered by **Clover Hosted Tokenization & Ecommerce Charges API**, intentionally architected through a decoupled gateway adapter pattern.

---

## 2. Restaurant Identity & Core Values
- **Legal & Trade Name**: Hoagy House Chicago
- **Store Location**: 7116 S Yates Blvd, Chicago, IL 60649 (South Shore, Chicago, IL)
- **Culinary Philosophy**:
  - Famous South Side Chicago Hoagies and Philly Steaks.
  - **Strict No-Pork Policy**: 100% beef and turkey products exclusively. No pork bacon, ham, or lard.
  - Signature Sweet Sauce and Hot Giardiniera toppings.
- **Operating Schedule**:
  - Monday – Saturday: 10:00 AM – 12:00 AM (Midnight)
  - Sunday: 10:00 AM – 11:00 PM
- **Fulfillment Channels**:
  - In-store pickup / carryout.
  - First-party direct local delivery (strictly restricted to a **3.0-mile delivery radius** from the restaurant).
  - External marketplace referrals (DoorDash, Uber Eats).

---

## 3. Business Goals & Objectives
1. **Direct Customer Ownership**: Eliminate 25%–30% third-party marketplace commissions by providing a superior first-party ordering experience.
2. **True Menu Flexibility**: Allow customers to customize their hoagies with exact bread choices, giardiniera/peppers, and add-on meats/cheeses with real-time price updates.
3. **Geographic Precision**: Enforce a strict 3-mile delivery boundary to ensure food arrives fresh, hot, and within 30–45 minutes, preventing unprofitable or out-of-zone delivery dispatch.
4. **Independent System of Record**: Decouple the restaurant's digital catalog, customer accounts, and order records from any single hardware POS vendor, maintaining complete sovereignty in Django while using Clover strictly as a merchant payment gateway.
5. **Operational Simplicity for Staff**: Provide an intuitive, responsive administrative portal (via Django Admin + Jazzmin) for kitchen staff to manage active menu items, "86" (mark out-of-stock) ingredients, verify incoming orders, and track fulfillment status.

---

## 4. System Stakeholders
| Stakeholder | Role | Primary Concerns |
| :--- | :--- | :--- |
| **Dine-in / Takeout Customers** | Mobile & desktop online customers | Fast ordering, clear allergen/pork-free information, seamless modifier customization, Google one-tap login, accurate pickup time estimates. |
| **Local Delivery Customers** | Neighborhood residents within 3 miles | Transparent delivery fee ($3.99), clear address validation, live order status updates, card security. |
| **Kitchen Operators / Expeditors** | Line cooks and store managers | Fast order receipt, legible order tickets with highlighted modifiers/special instructions, simple "86" out-of-stock toggling. |
| **Restaurant Owners / Management** | Business leadership | Daily revenue reconciliation, Clover transaction settlement, profit margins, coupon management, customer retention. |
| **System Administrators / Developers** | Engineering & Maintenance | Code modularity, test coverage, PCI DSS SAQ-A compliance, zero-downtime deployments, clean API contracts. |

---

## 5. Technology Stack Summary

### Frontend Architecture
- **Framework**: React 18+ with TypeScript
- **Bundler & Tooling**: Vite
- **Styling**: Tailwind CSS & Modular CSS variables (`#d97706` amber brand identity, dark theme `#0a0a0a` / `#121212`)
- **Icons**: Lucide React
- **Payment Elements**: Clover Ecommerce Hosted iFrame Tokenization SDK (`https://checkout.clover.com/sdk.js`)
- **State Management**: React Context / Custom Hooks with persistent LocalStorage cart hydration

### Backend Architecture
- **Framework**: Python 3.12+ / Django 5.x
- **API Engine**: Django REST Framework (DRF)
- **Database**: SQLite (Development) / PostgreSQL 16+ (Production staging)
- **Authentication**: `django-allauth`, `dj-rest-auth`, `djangorestframework-simplejwt` (Google OAuth 2.0 social login + JWT tokens)
- **Administration Theme**: `django-jazzmin` (Dark-themed, responsive dashboard)
- **CORS & Environment**: `django-cors-headers`, `python-decouple`
- **Geolocation / Distance Engine**: Geopy / Haversine formula calculation + Google Maps Geocoding integration fallback
- **Payment Processing**: Clover Ecommerce REST API (`https://scl-sandbox.clover.com/v1/charges` / production `https://scl.clover.com/v1/charges`) via Python HTTP client with strict adapter encapsulation.
