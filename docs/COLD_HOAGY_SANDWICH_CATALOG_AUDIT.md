# Audit of the 14 Missing Cold "Hoagy Sandwich" Items (Printed Menu PDF)

> [!IMPORTANT]
> **DO NOT AUTOMATICALLY SEED THESE ITEMS.** This document records the exact 14 menu items appearing under **"Hoagy Sandwich"** on Page 2 of the client's printed menu PDF that are currently absent from `HoagyHouseChicago/src/data/items.json` and the Django `catalog.Product` table. Inclusion requires explicit client confirmation.

---

## 1. Current State Comparison
- **Existing Menu (`items.json` & Django `catalog.Product`)**: Seeds **18 "Hot Sandwiches"** (`sandwiches` category — *Hoagy Philly Steak*, *Italian Beef*, *Jim Shoe*, *Gyros*, etc.) and **0 Cold Deli Hoagies**.
- **Printed Menu PDF (Page 2, Left Column)**: Lists a dedicated **"Hoagy Sandwich"** section containing **14 cold/deli sub sandwiches** priced across two roll sizes (**6 Inch** and **12 Inch**), separate from the middle column's **"Hot Sandwich"** section.

---

## 2. Exact Printed Menu Inventory (14 Items)

Shared Menu Sub-Heading: *"All come with oil, vinegar, lettuce, tomato, onion, pickle, peppers, cheese or your choice."*  
Shared Section Add-On: *"Extra hoagy meat $3.99"*  
Dietary Note: Confirm turkey/beef/non-pork compliance for *Hoagy Ham* / *Hoagy Salami* (menu notes *Turkey ham*, *Turkey salami*).

| # | Item Name | Printed Subtitle / Meats | 6 Inch Price | 12 Inch Price | Target Sub-Category (If Approved) |
| :-: | :--- | :--- | :---: | :---: | :--- |
| **1** | **Hoagy Sub** | Turkey ham & turkey salami | `$8.99` | `$13.99` | Hoagy Sandwiches |
| **2** | **Hoagy Turkey** | — | `$8.99` | `$13.99` | Hoagy Sandwiches |
| **3** | **Hoagy Ham** | Turkey ham | `$8.99` | `$13.99` | Hoagy Sandwiches |
| **4** | **Hoagy Salami** | Turkey salami | `$8.99` | `$13.99` | Hoagy Sandwiches |
| **5** | **Hoagy Roast Beef** | — | `$9.99` | `$13.99` | Hoagy Sandwiches |
| **6** | **Hoagy Combo** | Corned beef & roast beef | `$10.99` | `$14.99` | Hoagy Sandwiches |
| **7** | **Hoagy Pastrami** | — | `$8.99` | `$13.99` | Hoagy Sandwiches |
| **8** | **Hoagy Tuna** | — | `$8.99` | `$13.99` | Hoagy Sandwiches |
| **9** | **Hoagy Chicken Breast** | — | `$9.99` | `$13.99` | Hoagy Sandwiches |
| **10** | **Hoagy Gyros** | — | `$8.99` | `$13.99` | Hoagy Sandwiches |
| **11** | **Hoagy Steak** | — | `$9.99` | `$13.99` | Hoagy Sandwiches |
| **12** | **Hoagy BBQ** | — | `$9.99` | `$13.99` | Hoagy Sandwiches |
| **13** | **Hoagy Veggie** | — | `$7.99` | `$11.99` | Hoagy Sandwiches |
| **14** | **Super Hoagy** | Extra meat, 12 inch only | *N/A (—)* | `$13.99` | Hoagy Sandwiches |

---

## 3. Data Modeling Strategy (If Client Approves Inclusion)
1. **Variants (`ProductVariant`)**:
   - Items 1–13 receive 2 variants: `6 Inch` (default) and `12 Inch` with exact printed `price_cents` (`799`–`1099` and `1199`–`1499`).
   - Item 14 (`Super Hoagy`) receives 1 required variant: `12 Inch` (`1399`).
2. **Modifier Groups**:
   - **Included Deli Toppings (`MULTI`, Optional, $0.00 default-checked)**: Oil, Vinegar, Lettuce, Tomato, Onion, Pickle, Sweet Peppers, Hot Peppers, Cheese Choice.
   - **Deli Bread / Roll (`SINGLE`, Required, $0.00)**: French Hoagy Roll, Warm Pita, Wheat Roll (as confirmed by store).
   - **Deli Extras (`MULTI`, Optional)**: `Extra Hoagy Meat (+$3.99)` per printed PDF menu.
3. **Catalog Placement Question**:
   - Should these 14 items live inside the existing **Hot Sandwiches** category (renamed cleanly on Menu or under `sub_category="Hoagy Sandwiches"`), preserving the strict **7 Menu Categories**, or only be added after product photography is ready?
