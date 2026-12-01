# Product Variant & Modifier Architecture — Hoagy House Chicago

## 1. Exhaustive Audit of Every Frontend & Printed Menu Product

An item-by-item inspection was performed across:
1. `HoagyHouseChicago/src/data/items.json` (**85 frontend entries** mapping to **80 unique product names** in Django).
2. `HoagyHouseChicago/src/components/menu/ProductDetailModal.tsx` and the 3 attached modal screenshots (`Hoagy Philly Steak` and `Catfish`).
3. The attached 2-page printed Hoagy House Chicago restaurant menu PDF.

### 1.1 Critical Audit Findings Across All Product Categories

| Category | Item Count (`items.json`) | Printed Menu PDF Discrepancies & Real Structure | Current Frontend Modal Behavior | Required Variant / Modifier Pattern |
| :--- | :---: | :--- | :--- | :--- |
| **Hoagy Sandwich (Deli / Sub)** *(Printed PDF Page 2)* | **0** *(Missing!)* | Printed menu lists **14 deli hoagies** (*Hoagy Sub, Turkey, Ham, Salami, Roast Beef, Combo, Pastrami, Tuna, Chicken Breast, Gyros, Steak, BBQ, Veggie, Super Hoagy*) with *"All come with oil, vinegar, lettuce, tomato, onion, pickle, peppers, cheese or your choice"*, dual sizes **6 INCH ($7.99–$10.99) / 12 INCH ($11.99–$14.99)**, and *Extra hoagy meat $3.99*. **None of these 14 items are seeded yet!** | Absent from menu. | **Size Variation** (`6 Inch` vs `12 Inch`) + FreeIncluded Toppings (`Oil, Vinegar, Lettuce, Tomato, Onion, Pickle, Peppers`) + Paid Extras (`Extra Hoagy Meat +$3.99`, `Cheese +$1.49`). |
| **Hot Sandwiches** | 18 | Printed menu lists 18 hot sandwiches. **2 items have dual sizes**: `Hoagy Italian Beef` (`REG $9.99 / 12" $14.99`) and `Hoagy Jim Shoe` (`6" $10.99 / 12" $14.99`). Also `Hoagy Gyros Dinner` ($16.99) is a full dinner platter, NOT a bun sandwich! | `ProductDetailModal` hardcodes `Choice of Bread / Roll`, `Peppers & Heat`, and `Cheeses & Extra Protein` for ALL `category === "sandwiches"`, even `Hoagy Gyros Dinner` or `Hoagy Hot Dog` (which shouldn't ask "Choice of Bread: Warm Pita"). | Per-product attachment: Hot sandwiches get `Bread` (unless Pita/Polish/Hot Dog fixed), `Italian Beef Dipping Style` (Dry/Wet/Dipped), `Peppers`, `Size` (where applicable), and `Extras` (`+$1.49` cheese, `+$2.49` turkey bacon/gyro, `+$4.99` steak per printed menu!). |
| **Burgers** | 7 | `Burger`, `Cheese Burger`, `Double Hamburger`, `Double Cheese Burger`, `1/2 lb Steak Burger`, `Double Steak Burger`, `Gyro Burger`. | Hardcodes sandwich bread options (`French Hoagy Roll`, `Warm Pita`) + `Extra Angus Patty (+$3.50)`. | Burgers need **Bun Choice** (Sesame Bun / Toasted Garlic Brioche +$0.75), **Included Toppings** (Lettuce, Tomato, Onion, Pickle, Ketchup, Mustard, Mayo), **Cheese**, and **Extra Patty / Turkey Bacon**. |
| **Chicken Wings** | 4 | `3 Wings (With fries)`, `6 Wings (Dinner)`, `10 Wings (Dinner)`, `20 Wings (With fries)`. | Shows ONLY *"Preparation & Serving Style: Fresh Made to Order / Packed Hot & Fresh"*! **Missing Sauce selection, Mild Sauce option, and Dinner Side selection.** | Wing Sauce / Seasoning (`Chicago Mild Sauce`, `BBQ`, `Buffalo Hot`, `Lemon Pepper`, `Plain`) + Side Choice for Dinners (Cole Slaw, Bread, Fries). |
| **Fried Chicken (Legs & Thighs + Nuggets)** | 6 | `2/6/10/20 Pcs Legs & Thighs With fries`, plus `Chicken Nuggets (Small $5.99 / Large $7.99)` (currently split as 2 separate rows with identical name `Chicken Nuggets`). | Same hardcoded stub (*Fresh Made to Order / Packed Hot & Fresh*). No Dipping Sauce or Seasoning choice. | Merge `Chicken Nuggets` into 1 product with **Size** (`Small $5.99`, `Large $7.99`) + **Dipping Sauce** (`BBQ`, `Ranch`, `Mild Sauce`, `Honey Mustard`). |
| **Fish Dinners & Grilled Fish** | 7 | **4 multi-piece items** have 3 sizes: `Catfish Fillets (2/3/4 PC)`, `Tilapia Fillets (2/3/4 PC)`, `Perch (3/4/5 PC)`, `Grilled Catfish Fillet (2/3/4 PC)`, `Grilled Tilapia (2/3/4 PC)`. Currently prices show `"$13.99 / $15.99 / $17.99"` and **checkout only ever charges the base `$13.99`**! | As shown in attached `Catfish` screenshot (`media_1796142333587_5f097ed4.png`), shows zero piece selection, zero Tartar/Hot Sauce/Lemon Pepper seasoning options! | **Required Piece-Count Size Selector** (`2 PC`, `3 PC +$2.00`, `4 PC +$4.00`) + **Preparation/Seasoning** (`Lemon Pepper`, `Tartar Sauce`, `Hot Sauce`, `Plain`) + **Side Choice**. |
| **Shrimp & Seafood** | 6 | `Shrimp` (10pc w/ fries $10.99, 20pc w/ fries $18.99), `Jumbo Shrimp` (5/6/10/12 pcs). Currently stored as **6 separate duplicate-named rows** (`Shrimp`, `Shrimp`, `Jumbo Shrimp` x4). | Same stub; no Cocktail/Tartar sauce or Lemon Pepper selector. | Consolidate or retain clear size variants + Sauce choice (`Cocktail Sauce`, `Tartar Sauce`, `Hot Sauce`, `Mild Sauce`). |
| **Rice Bowls & Salads** | 6 | Printed PDF explicitly says: **`Rice Bowl: Chicken, steak or gyro ($12.99)`**! Frontend currently has zero selector for Chicken vs Steak vs Gyro protein! Salads (`Garden`, `Gyro`, `Grilled Chicken`, `Philly Steak`, `Greek`) have no Dressing choice (`Ranch`, `Greek`, `Italian`, `French`, `Oil & Vinegar`). | Same stub! **Customer ordering a Rice Bowl cannot pick Chicken, Steak, or Gyro!** | `Rice Bowl` -> **Required Protein Choice** (`Grilled Chicken`, `Philly Steak`, `Gyro Meat`) + Sauce. Salads -> **Choice of Salad Dressing**. |
| **Sides & Extras** | 20 | Printed menu lists 9 standalone `Extras` (Cheese $1.49, Turkey Bacon $2.49, Gyro Meat $2.49, Steak $4.99, Giardiniera $0.99...) + 11 `Sides`. Notice `French Fries (Small)` is shown on PDF, plus `Cheese Sticks 6 pc`, `Cole Slaw Large`. | Same stub. Note mismatch between `items.json` Prices vs `seed_modifiers.py` Prices (`Extra Philly Meat` in modal was `$3.50` vs printed menu `Steak $4.99`, `Cheese` in modal `$1.00` vs menu `$1.49`). | Standalone sides/extras have optional Prep/Dip modifiers (e.g., Ranch for Onion Rings/Mushrooms, Marinara for Cheese Sticks). |
| **Beverages & Milkshakes** | 11 | **2 multi-size beverages**: `Fountain Drink (16 oz $1.99 / 32 oz $2.99)` and `Slushie (2 sizes $3.99 / $5.99)` have **NO size picker**! **Multiple flavor items** (`Can Pop`, `20 oz Bottle`, `2 Liter Pop`: *"Pepsi, Mountain Dew, Starry, Dr Pepper, Crush Orange"*) have **NO flavor selector**! `Slushie` lacks flavor choice. Milkshakes (`Chocolate`, `Strawberry`, `Vanilla`) lack Whipped Cream option. | Shows `"Fresh Made to Order"` / `"Packed Hot & Fresh"` **even on a bottled Pepsi or Fountain Drink!** (Critically wrong UX). | Drinks -> **Size Variant** (`16 oz` / `32 oz`) + **Flavor Group** (`Pepsi`, `Diet Pepsi`, `Mountain Dew`, `Starry`, `Dr Pepper`, `Orange Crush`, `Lemonade`). Remove cooking stub from beverages! |

---

## 2. Answering the 12 Architectural Design Questions (Section 3)

### Q1 & Q2: How should modifier groups be created, and can they be reused across products?
Yes. POS architectures (Toast, Square, Clover) separate **Modifier Group Templates** from **Product Attachments**:
- Admin creates reusable `ModifierGroup` templates once (e.g., `"Hot Sandwich Bread"`, `"Pepsi Beverage Flavors"`, `"Salad Dressing"`, `"Wing Sauce"`).
- Changes to an ingredient (e.g., marking `"Hot Giardiniera"` out of stock on Friday night) automatically propagate to every sandwich linked to that group.

### Q3, Q4, Q5: How do we attach different modifier groups to different products & allow product-specific options?
We implement a **3-tier normalized relationship** (`Product` -> `ProductModifierGroup` (through-table) -> `ModifierGroup` -> `ModifierOption`) PLUS a **`ProductVariant` (Size/Portion)** layer:

```mermaid
erDiagram
    PRODUCT ||--o{ PRODUCT_VARIANT : "has sizes / pieces"
    PRODUCT ||--o{ PRODUCT_MODIFIER_GROUP : "links to"
    MODIFIER_GROUP ||--o{ PRODUCT_MODIFIER_GROUP : "assigned via"
    MODIFIER_GROUP ||--o{ MODIFIER_OPTION : "contains"

    PRODUCT {
        int id PK
        string name
        int base_price_cents
        boolean is_in_stock
    }
    PRODUCT_VARIANT {
        int id PK
        int product_id FK
        string name "e.g. 6 Inch / 12 Inch / 3 Piece"
        int price_cents "Exact price for this variant (999 or 1499)"
        boolean is_default
        boolean is_available
        int sort_order
    }
    MODIFIER_GROUP {
        int id PK
        string name "e.g. Choice of Bread / Roll"
        string internal_name "HOT_SANDWICH_BREAD"
        string selection_type "SINGLE | MULTI"
        boolean is_required
        int min_required
        int max_allowed
    }
    PRODUCT_MODIFIER_GROUP {
        int id PK
        int product_id FK
        int modifier_group_id FK
        int display_order
        boolean override_is_required "optional per-product override"
    }
    MODIFIER_OPTION {
        int id PK
        int modifier_group_id FK
        string name "e.g. Toasted Garlic Brioche"
        int price_cents "75 ($0.75)"
        boolean is_default
        boolean is_available
        int sort_order
    }
```

**Why BOTH `ProductVariant` AND `ModifierGroup`?**
- **True Sizes / Portions** (`6" $10.99` vs `12" $14.99`, `2 PC $13.99` vs `3 PC $15.99` vs `4 PC $17.99`, `16 oz $1.99` vs `32 oz $2.99`) change the *base product price* and differ sharply from item to item (`$10.99 -> $14.99` is `+$4.00`, whereas `$9.99 -> $14.99` is `+$5.00`, and `Perch` increases `+$3.00` then `+$2.00`). Using `ProductVariant` with explicit `price_cents` prevents confusing delta math!
- **Customizations / Add-ons** (Bread, Protein for Rice Bowl, Peppers, Cheeses, Sauces, Flavors, Sides) are shared across many menu items via `ModifierGroup`.

### Q6 & Q7: How should Required/Optional & Min/Max Selection Limits work?
- Every `ModifierGroup` defines: `selection_type` (`SINGLE` radio or `MULTI` checkbox), `is_required`, `min_required` (`>= 1` if required), `max_allowed` (`1` for `SINGLE`, or e.g. `4` for `MULTI`, `0` = unlimited).
- **Server-side Cart Validation (`PricingEngine`)**:
  - For every attached `ModifierGroup`, verify `min_required <= count(selected_options_in_group) <= max_allowed`.
  - If violated (e.g., customer submits `Rice Bowl` without selecting `Chicken`, `Steak`, or `Gyro`), reject with HTTP 400 and clear field error: `"Please select 1 option from Choice of Protein."`

### Q8: How should additional prices be calculated?
All math happens in **integer cents (`int`)** on the backend:
$$\text{Unit Price (cents)} = (\text{Variant Price or Product Base Price}) + \sum_{m \in \text{Selected Modifiers}} m.\text{price\_cents}$$
$$\text{Line Total (cents)} = \text{Unit Price (cents)} \times \text{Quantity}$$
Frontend displays prices purely for immediate preview and always reconciles against `POST /api/cart/calculate/` before checkout.

### Q9: How should unavailable ("86'd") options be handled?
- **Catalog API**: Inactive `ModifierOption`s (`is_available=False`) or inactive `ProductVariant`s are returned with `"isAvailable": false` (so frontend renders them disabled/`Sold Out` or hides them — never auto-selected as default!).
- **Cart / Checkout API**: If a user already has an item in `localStorage` with a newly 86'd option or product, `/api/cart/calculate/` refuses checkout with HTTP 400 and explicit warning naming the sold-out modifier/item so they can re-select.

### Q10: How should customized products be saved in the Cart?
- Each `CartItem` must carry a **configuration fingerprint** (`variant_id` + sorted list of `modifier_option_ids`).
- Ordering **2x Philly Steak (Garlic Brioche)** and **1x Philly Steak (French Roll + Extra Meat)** creates **two distinct `CartItem` rows**, never merging/overwriting options on a single product ID! (Current frontend `CartContext.tsx` deduplicates only by `it.id`, which is a bug we will fix using a composite `cartLineKey`).

### Q11 & Q12: How should selected options & historical prices be stored on an Order?
Never rely solely on ForeignKeys to mutable catalog rows for historical receipts!
- Replace plain-text `modifiers_summary` dependency with a normalized immutable snapshot child model **`ApplicationOrderItemModifier`** (while also keeping a formatted `modifiers_summary` text cache for fast 80mm KOT thermal printing):
  - `order_item` (FK to `ApplicationOrderItem`, `on_delete=CASCADE`)
  - `modifier_option` (`SET_NULL`, nullable optional reference for analytics only — deleting a modifier later NEVER breaks past orders)
  - `group_name_snapshot` (`CharField(128)` — e.g., `"Choice of Bread / Roll"`)
  - `option_name_snapshot` (`CharField(128)` — e.g., `"Toasted Garlic Brioche"`)
  - `price_cents_snapshot` (`PositiveIntegerField` — e.g., `75` cents captured at checkout time)
- Also store immutable item-level snapshots on `ApplicationOrderItem`:
  - `variant_id_snapshot` (`PositiveIntegerField(null=True, blank=True)`)
  - `variant_name_snapshot` (`CharField(128, blank=True)` — e.g., `"12 Inch"` or `"3 Pieces"`)
  - `base_price_cents_snapshot` (`PositiveIntegerField` — base/variant price at purchase time)
  - `unit_price_cents` (`base_price_cents_snapshot + sum(price_cents_snapshot)`)
- **Result**: Even if tomorrow the owner raises `12 Inch Italian Beef` from `$14.99` to `$16.49`, renames a modifier group, or deletes a seasonal side item, every historical order invoice, email receipt, and tax report stays 100% mathematically unchanged.

---

## 2A. Formal Entity Boundaries (`Product` vs. `ProductVariant` vs. `ModifierGroup` vs. `ModifierOption`)

| Entity | Role in Catalog | Examples in Hoagy House | Controls Base Price? | Shared Across Products? | When to Use |
| :--- | :--- | :--- | :---: | :---: | :--- |
| **`Product`** | The core menu dish / catalog entry (`catalog.Product`). | *Hoagy Italian Beef*, *1/2 lb Steak Burger*, *Catfish Fillets*, *Rice Bowl*, *Fountain Drink* | Sets default/starting `price_cents` (lowest variant price if variants exist) | No | Every distinct dish on the menu. |
| **`ProductVariant`** | Fixed size, portion count, or volume of a specific `Product`. Each variant defines its own **absolute price** (`price_cents`), SKU/label, availability, and default flag. | `Regular ($9.99)` vs `12 Inch ($14.99)`; `2 PC ($13.99)` / `3 PC ($15.99)` / `4 PC ($17.99)`; `16 oz ($1.99)` / `32 oz ($2.99)` | **Yes (overrides/sets item base price directly)** | **No — product-specific** (because `Italian Beef` 12" is `+$5.00` while `Jim Shoe` 12" is `+$4.00`) | Whenever changing the size/piece-count alters the core price non-uniformly. |
| **`ModifierGroup`** | A named customization category with cardinality & validation rules (`SINGLE`/`MULTI`, `is_required`, `min_required`, `max_allowed`). | *Choice of Bread*, *Rice Bowl Protein*, *Italian Beef Dip Style*, *Peppers & Heat*, *Pepsi Flavors*, *Wing Sauce* | No (container for options) | **Yes — reusable template** via `ProductModifierGroup` | Any customization axis attached to 1 or many products. |
| **`ProductModifierGroup`** *(Through-Model)* | Product-specific attachment binding a `Product` to a `ModifierGroup` with `display_order` and optional per-product `override_is_required`, `override_min_required`, `override_max_allowed`. | Attach *Bread* (Required) to *Philly Steak*, NOT to *Hot Dog* or *Gyros Dinner*; enforce *Protein* (Min=1, Max=1) on *Rice Bowl*. | No | Connects Product <-> Group | Guarantees two products can reuse the same group while customizing order or limits. |
| **`ModifierOption`** | An individual selectable topping, protein, sauce, flavor, bread, or add-on belonging to a `ModifierGroup`. | *Toasted Garlic Brioche (+$0.75)*, *Hot Giardiniera (+$0.00)*, *Provolone (+$1.49)*, *Extra Steak (+$4.99)*, *Grilled Chicken (+$0.00)* | **Yes (additive delta in `price_cents` added on top of `Product`/`ProductVariant` base)** | Inherited cleanly whenever its parent `ModifierGroup` is attached | Toppings, upgrades, sauces, proteins, and beverage flavors. |

> **Printed Menu Cross-Reference**: The 14 Cold "Hoagy Sandwich" items appearing exclusively on Page 2 of the printed PDF menu are documented separately in [COLD_HOAGY_SANDWICH_CATALOG_AUDIT.md](file:///c:/Users/dsaiv/OneDrive/Documents/Desktop/personal/HoagyHouseChicago/backend/docs/COLD_HOAGY_SANDWICH_CATALOG_AUDIT.md) and will **not** be seeded unless explicitly confirmed.

---

## 3. Target API Response Structure (`GET /api/catalog/products/hoagy-italian-beef/`)

```json
{
  "id": 3,
  "name": "Hoagy Italian Beef",
  "slug": "hoagy-italian-beef",
  "category": "sandwiches",
  "categoryName": "Hot Sandwiches",
  "subCategory": "Hot Sandwiches",
  "shortDescription": "Slow-roasted seasoned Chicago Italian beef",
  "description": "Thinly sliced tender halal roast beef simmered in seasoned au jus and served hot on hearth-baked bread.",
  "highlights": [
    "100% Halal Roast Beef — No Pork",
    "Available Regular or 12 Inch",
    "Customize Dip Style (Dry, Wet, or Dipped)"
  ],
  "price": "$9.99 – $14.99",
  "numericPrice": 9.99,
  "price_cents": 999,
  "img": "http://127.0.0.1:8001/media/products/italian-beef-sandwich.webp",
  "images": [
    { "id": 12, "url": "http://127.0.0.1:8001/media/products/italian-beef-sandwich.webp", "isPrimary": true }
  ],
  "isInStock": true,
  "isPopular": true,
  "isHalalCertified": true,
  "variants": [
    { "id": 101, "name": "Regular", "priceCents": 999, "numericPrice": 9.99, "formattedPrice": "$9.99", "isDefault": true, "isAvailable": true },
    { "id": 102, "name": "12 Inch", "priceCents": 1499, "numericPrice": 14.99, "formattedPrice": "$14.99", "isDefault": false, "isAvailable": true }
  ],
  "modifierGroups": [
    {
      "id": 1,
      "name": "Choice of Bread / Roll",
      "selectionType": "SINGLE",
      "isRequired": true,
      "minRequired": 1,
      "maxAllowed": 1,
      "options": [
        { "id": 11, "name": "French Hoagy Roll", "priceCents": 0, "priceAdjustment": 0.0, "isDefault": true, "isAvailable": true },
        { "id": 12, "name": "Toasted Garlic Brioche", "priceCents": 75, "priceAdjustment": 0.75, "isDefault": false, "isAvailable": true }
      ]
    },
    {
      "id": 6,
      "name": "Italian Beef Juice Style",
      "selectionType": "SINGLE",
      "isRequired": true,
      "minRequired": 1,
      "maxAllowed": 1,
      "options": [
        { "id": 31, "name": "Wet (Ladle of Au Jus)", "priceCents": 0, "isDefault": true, "isAvailable": true },
        { "id": 32, "name": "Dipped (Full Roll Dip)", "priceCents": 0, "isDefault": false, "isAvailable": true },
        { "id": 33, "name": "Dry (Jus on Side)", "priceCents": 0, "isDefault": false, "isAvailable": true }
      ]
    }
  ]
}
```
