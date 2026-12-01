# 04. System Architecture & Component Design

## 1. High-Level Architecture Overview

Hoagy House Chicago is built on a modern, decoupled three-tier architecture:
1. **Presentation Layer (Client)**: React 18 Single Page Application (SPA) running in the customer's browser. Integrates Clover's Hosted iFrame SDK for PCI-compliant card tokenization.
2. **Application & API Layer (Django Backend)**: RESTful API built on Django 5.x and Django REST Framework (DRF), encapsulating business rules, geographic verification, catalog management, and payment gateway coordination.
3. **Data & External Services Layer**:
   - Primary Database: PostgreSQL (Production) / SQLite (Development).
   - Clover Payment Cloud: Clover SCL REST API for transaction settlement.
   - Geocoding Service: Haversine distance engine with Google Geocoding fallback.

```mermaid
flowchart TD
    subgraph Client["Presentation Tier (Browser / Mobile)"]
        UI["React 18 / Vite SPA (HoagyHouse UI)"]
        Cart["Cart & Checkout State Machine"]
        CloverSDK["Clover Hosted iFrame SDK"]
    end

    subgraph API["Application Tier (Django 5 + DRF)"]
        Gateway["Nginx Reverse Proxy / SSL Termination & /media/ Serving"]
        ContentApp["apps.content (Homepage, Banners, 8 Showcase Cards, SiteSettings)"]
        AuthApp["apps.authentication (Google OAuth + JWT + SavedAddresses)"]
        CatalogApp["apps.catalog (Menu, Media Gallery, Variants & Modifiers)"]
        CartApp["apps.cart (Pricing, Tax & Coupons)"]
        GeoEngine["Geolocation & 3-Mile Distance Engine"]
        OrdersApp["apps.orders (FSM, Immutable Modifier Snapshots & KOT)"]
        PaymentAdapter["apps.payments (Clover Adapter & Server-Amount Guard)"]
        AdminApp["Django Admin + Jazzmin (Kitchen & Menu Console)"]
    end

    subgraph External["External Infrastructure & Persistence"]
        DB[("PostgreSQL Database / SQLite")]
        CloverAPI["Clover Ecommerce SCL (/v1/charges)"]
        GoogleOAuth["Google Identity Services"]
        GoogleGeo["Google Maps Geocoding API"]
    end

    UI --> Cart
    Cart --> CloverSDK
    CloverSDK -- "1. Tokenize Card" --> CloverAPI
    CloverSDK -- "2. Return clover_token" --> Cart

    UI -- "REST / JSON" --> Gateway
    Gateway --> AuthApp
    Gateway --> CatalogApp
    Gateway --> CartApp
    Gateway --> OrdersApp
    Gateway --> PaymentAdapter
    Gateway --> AdminApp

    AuthApp --> GoogleOAuth
    CartApp --> GeoEngine
    GeoEngine --> GoogleGeo
    PaymentAdapter -- "3. POST /v1/charges" --> CloverAPI

    CatalogApp --> DB
    CartApp --> DB
    OrdersApp --> DB
    PaymentAdapter --> DB
    AuthApp --> DB
```

---

## 2. Decoupled Payment Gateway Adapter Pattern

A fundamental architectural mandate is that **Clover must not be hardcoded into the business logic**. We employ the **Adapter / Strategy Pattern**:
- The `apps.orders` application knows only about an abstract `PaymentGatewayInterface`.
- The `apps.payments.adapters.clover.CloverPaymentAdapter` implements this interface.
- If Hoagy House ever migrates from Clover to Stripe, Square, or Authorize.Net, only a new adapter file is created without modifying order or cart logic.

```mermaid
classDiagram
    class PaymentGatewayInterface {
        <<interface>>
        +create_charge(order, payment_token, idempotency_key) PaymentResult
        +refund_charge(transaction_id, amount_cents) RefundResult
        +get_public_config() dict
    }

    class CloverPaymentAdapter {
        -api_key: str
        -merchant_id: str
        -base_url: str
        +create_charge(order, payment_token, idempotency_key) PaymentResult
        +refund_charge(transaction_id, amount_cents) RefundResult
        +get_public_config() dict
    }

    class StripePaymentAdapter {
        -secret_key: str
        +create_charge(order, payment_token, idempotency_key) PaymentResult
        +refund_charge(transaction_id, amount_cents) RefundResult
        +get_public_config() dict
    }

    PaymentGatewayInterface <|.. CloverPaymentAdapter : implements
    PaymentGatewayInterface <|.. StripePaymentAdapter : implements (future)
```

---

## 3. Security Zones & Network Boundaries

```mermaid
flowchart LR
    subgraph Zone0["Public Internet"]
        Customer["Customer Device"]
    end

    subgraph Zone1["DMZ / Edge"]
        Nginx["Nginx Reverse Proxy (TLS 1.3 / Rate Limiting)"]
    end

    subgraph Zone2["Application Boundary"]
        Django["Django REST Framework API Workers (Gunicorn)"]
    end

    subgraph Zone3["Secure Persistence & Gateway"]
        Postgres[("PostgreSQL (Private Subnet)")]
        Clover["Clover PCI Certified Cloud"]
    end

    Customer -- "HTTPS:443" --> Nginx
    Nginx -- "Proxy Pass (Unix Socket)" --> Django
    Django -- "TCP:5432 (Encrypted)" --> Postgres
    Django -- "HTTPS Outbound (API Key Auth)" --> Clover
```

---

## 4. End-to-End Cart Calculation & Order Data Flow

```mermaid
sequenceDiagram
    autonumber
    actor Customer as Customer (Browser)
    participant Cart as Frontend Cart
    participant CloverSDK as Clover Hosted iFrame
    participant API as Django API
    participant CloverAPI as Clover SCL Gateway
    participant DB as Database

    Customer->>Cart: Selects Hoagy with Garlic Brioche & Extra Philly Meat
    Customer->>Cart: Chooses Delivery & Enters 7300 S Shore Dr
    Cart->>API: POST /api/cart/calculate/ (items, modifiers, address)
    API->>API: 1. Validate modifier prices against DB
    API->>API: 2. Calculate Distance (7300 S Shore Dr -> 7116 S Yates) = 1.1 mi (<= 3.0 mi OK)
    API->>API: 3. Compute Subtotal + 10.25% Chicago Tax + $3.99 Fee
    API-->>Cart: Returns Verified Breakdown ($21.48 total)

    Customer->>CloverSDK: Enters Card Number, Expiry, CVV in Hosted Fields
    CloverSDK->>CloverAPI: Tokenize Card Data (PCI SAQ-A)
    CloverAPI-->>CloverSDK: Returns token: 'clv_123456789'
    CloverSDK-->>Cart: Token handoff to checkout form

    Cart->>API: POST /api/cart/checkout-order/ (cart data, address, fulfillment)
    API->>DB: Create Order (Status: PENDING, Number: 'HH-2610-82F1')
    API-->>Cart: Returns order_number & order_id

    Cart->>API: POST /api/payments/charge/ (order_id, clover_token, idempotency_key)
    API->>CloverAPI: POST /v1/charges (amount: 2148, source: 'clv_123456789')
    CloverAPI-->>API: HTTP 200 (charge_id: 'ch_987654321', status: 'PAID')
    API->>DB: Save PaymentTransaction & Update Order Status to 'CONFIRMED'
    API-->>Cart: Payment Success & Order Confirmation Details
    Cart->>Customer: Renders Order Confirmation Screen with Live Tracker
```
