# 05. Database Design & Entity Relationship Diagram (ERD)

## 1. Overview
The Hoagy House Chicago data model is engineered for high data integrity, strict financial auditing, flexible food customization, and complete operational decoupling from POS providers. 

---

## 2. Entity Relationship Diagram (ERD)

```mermaid
erDiagram
    CUSTOM_USER ||--o{ SAVED_ADDRESS : "has up to 3"
    CUSTOM_USER ||--o{ ORDER : "places"
    
    CATEGORY ||--o{ PRODUCT : "contains"
    PRODUCT ||--o{ PRODUCT_MODIFIER_GROUP : "configures"
    MODIFIER_GROUP ||--o{ PRODUCT_MODIFIER_GROUP : "belongs to"
    MODIFIER_GROUP ||--o{ MODIFIER_OPTION : "offers"

    ORDER ||--o{ ORDER_ITEM : "contains"
    ORDER_ITEM ||--o{ ORDER_ITEM_MODIFIER : "customized with"
    ORDER ||--o{ PAYMENT_TRANSACTION : "settled by"
    COUPON ||--o{ ORDER : "applied to"

    CUSTOM_USER {
        bigint id PK
        string email UK "Primary identity"
        string full_name
        string phone_number
        string google_sub UK "Nullable"
        boolean is_staff
        boolean is_active
        datetime date_joined
    }

    SAVED_ADDRESS {
        bigint id PK
        bigint user_id FK
        string label "Home, Work, etc."
        string street_address
        string apartment_suite "Optional"
        string city "Chicago"
        string state "IL"
        string postal_code "60649, etc."
        float latitude
        float longitude
        string delivery_notes
        boolean is_default
    }

    CATEGORY {
        bigint id PK
        string name "Sandwiches, Burgers, etc."
        string slug UK
        string description
        string image_url
        int display_order
        boolean is_active
    }

    PRODUCT {
        bigint id PK
        bigint category_id FK
        string name "Chicago Sweet Steak"
        string slug UK
        string description
        decimal base_price "e.g. 11.99"
        string image_url
        boolean is_available "86-list toggle"
        boolean is_popular
        boolean is_halal_certified "Always True"
        int display_order
    }

    MODIFIER_GROUP {
        bigint id PK
        string name "Bread Selection, Extras"
        string internal_name
        string selection_type "SINGLE or MULTI"
        int min_required "e.g. 1 for Bread, 0 for Extras"
        int max_allowed "e.g. 1 for Bread, 5 for Extras"
        boolean is_required
        int display_order
    }

    MODIFIER_OPTION {
        bigint id PK
        bigint group_id FK
        string name "French Hoagy Roll, Provolone"
        decimal price_adjustment "e.g. 0.00, 1.00, 3.50"
        boolean is_available
        int display_order
    }

    PRODUCT_MODIFIER_GROUP {
        bigint id PK
        bigint product_id FK
        bigint modifier_group_id FK
        int display_order
    }

    COUPON {
        bigint id PK
        string code UK "e.g. HOAGY10"
        string discount_type "PERCENTAGE or FIXED"
        decimal discount_value
        decimal min_order_subtotal
        int usage_limit
        int times_used
        datetime valid_from
        datetime valid_until
        boolean is_active
    }

    ORDER {
        bigint id PK
        string order_number UK "HH-2610-XXXX"
        bigint user_id FK "Nullable for guests"
        string guest_name
        string guest_email
        string guest_phone
        string fulfillment_type "PICKUP or DELIVERY"
        string delivery_street
        string delivery_apt
        string delivery_city
        string delivery_state
        string delivery_zip
        float delivery_distance_miles
        string delivery_notes
        decimal subtotal
        decimal discount_amount
        decimal tax_rate "0.1025"
        decimal tax_amount
        decimal delivery_fee "3.99 or 0.00"
        decimal tip_amount
        decimal total_amount
        string payment_status "PENDING, AUTHORIZED, PAID, FAILED, REFUNDED"
        string order_status "RECEIVED, CONFIRMED, PREPARING, READY, COMPLETED, CANCELLED"
        datetime estimated_ready_at
        datetime created_at
        datetime updated_at
    }

    ORDER_ITEM {
        bigint id PK
        bigint order_id FK
        bigint product_id FK "Nullable if archived"
        string product_name "Snapshot"
        decimal unit_base_price "Snapshot"
        int quantity
        decimal line_total
        string special_instructions
    }

    ORDER_ITEM_MODIFIER {
        bigint id PK
        bigint order_item_id FK
        string group_name "Snapshot: Bread"
        string option_name "Snapshot: Garlic Brioche"
        decimal additional_price "Snapshot: 0.75"
    }

    PAYMENT_TRANSACTION {
        bigint id PK
        bigint order_id FK
        string provider "CLOVER"
        string transaction_type "CHARGE or REFUND"
        string gateway_charge_id "Clover Charge ID"
        string idempotency_key UK
        int amount_cents
        string currency "USD"
        string status "SUCCEEDED or FAILED"
        string card_brand "VISA, MC, etc."
        string card_last4 "4242"
        json raw_response
        datetime created_at
    }
```

---

## 3. Data Integrity & Historical Snapshot Architecture

A critical rule in restaurant e-commerce is that **order records must be immutable snapshots**:
1. When a customer orders a *"Chicago Sweet Steak"* for `$11.99` with *"Garlic Brioche"* (`+$0.75`), the `ORDER_ITEM` and `ORDER_ITEM_MODIFIER` store literal strings (`"Chicago Sweet Steak"`, `"Garlic Brioche"`) and numerical values (`11.99`, `0.75`).
2. If the restaurant owner later raises the base price to `$12.99` or deletes the garlic brioche option from the menu catalog, historical accounting, tax audits, and receipts remain 100% accurate.

---

## 4. Key Constraints & Indexing Strategy
- `ORDER.order_number`: Unique index, B-Tree indexed for fast customer/counter search.
- `ORDER.created_at`: Indexed for reporting, daily kitchen dashboard queries, and date-range filtering.
- `ORDER.order_status`: Indexed for active kitchen queue filtering (`order_status__in=['RECEIVED', 'CONFIRMED', 'PREPARING']`).
- `PAYMENT_TRANSACTION.idempotency_key`: Unique constraint to prevent duplicate charges at the database level.
- `CUSTOM_USER.email`: Case-insensitive unique index (`CICharField` / lowercase normalizer).
- `SAVED_ADDRESS`: Application-level validator enforcing $\le 3$ addresses per user.
