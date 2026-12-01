# Category Configuration Audit — Homepage (8) vs. Menu Page (7)

## 1. Root Cause of the Category Discrepancy
Auditing the live frontend code reveals an exact structural mismatch between the **Homepage** (`HoagyHouseChicago/src/pages/home/FeaturedSection.tsx`) and the **Menu Page** (`HoagyHouseChicago/src/data/categories.json`) as well as the current Django database (`catalog.Category`):

- **Homepage (`FeaturedSection.tsx` lines 28–134)** displays **8 visual category cards** (`4x2` grid on desktop, `2x4` on mobile).
- **Menu Page (`categories.json` lines 1–50)** and **Django (`catalog.Category`)** currently store **7 active food categories**.
- **The Error**: Previously, **`FRIED CHICKEN` (#3)** and **`CRISPY WINGS` (#6)** on the homepage were merged into one menu category (`"Chicken & Wings"`), AND both Card #3 and Card #6 in `FeaturedSection.tsx` were wired to `"id": "chicken"`. Meanwhile, Rice Bowls & Salads were grouped (`bowls-salads`), Sides & Extras were grouped (`sides-extras`), and Beverages & Milkshakes were grouped (`beverages`).

---

## 2. Exact Side-by-Side Comparison

| # | Homepage Category (`FeaturedSection.tsx` — 8 Cards) | Homepage Visual Image | Menu Page Category (`categories.json` — 7 Categories) | Menu Item Count | Alignment / Issue Found |
| :-: | :--- | :--- | :--- | :---: | :--- |
| **1** | **HOT SANDWICHES**<br/>(*Hot Sandwiches & Philly Steaks*) | `images/categories/italian-beef-sandwich.webp` | **Hot Sandwiches** (`sandwiches`) | 18 | **Missing**: 14 cold *Hoagy Sandwiches* (6"/12") from printed menu PDF are not included yet! |
| **2** | **SMASH BURGERS**<br/>(*Fresh Smash Burgers*) | `images/categories/signature-cheeseburger.webp` | **Burgers** (`burgers`) | 7 | Clean 1:1 match. |
| **3** | **FRIED CHICKEN**<br/>(*Crispy Fried Chicken*) | `images/categories/crispy-chicken-wings.webp` | **Chicken & Wings** (`chicken`) | 10 *(combined)* | **Merged Incorrectly!** Printed menu clearly separates *Legs & Thighs / Nuggets* from *Chicken Wings*. Homepage image also swaps Wings photo onto Fried Chicken! |
| **4** | **CRISPY SEAFOOD**<br/>(*Catfish & Jumbo Shrimp*) | `images/categories/shrimp-fries-basket.webp` | **Fish & Seafood** (`fish`) | 13 | Clean match (*Fish Dinners*, *Grilled Fish*, *Shrimp*). |
| **5** | **RICE BOWLS**<br/>(*Flame-Grilled Rice Bowls*) | `images/categories/chicken-rice-bowl.webp` | **Rice Bowls & Salads** (`bowls-salads`) | 6 | Combines *Rice Bowl* (1 item) + *Salads* (5 items) on Menu, while Homepage highlights *Rice Bowls*. |
| **6** | **CRISPY WINGS**<br/>(*Hot & Crispy Wings*) | `images/categories/golden-chicken-bites.webp` | *(Merged into `chicken` above!)* | — | **No dedicated Menu filter!** Clicking *CRISPY WINGS* navigates to the exact same `chicken` view as *FRIED CHICKEN*. |
| **7** | **CRISPY FRIES**<br/>(*Golden Shoestring Fries*) | `images/categories/shoestring-fries.webp` | **Sides & Extras** (`sides-extras`) | 20 | Combines *Sides* (11) + *Extras* (9). Homepage markets *Crispy Fries*. |
| **8** | **THICK SHAKES**<br/>(*Hand-Spun Milkshakes*) | `images/categories/chocolate-milkshake.webp` | **Beverages & Shakes** (`beverages`) | 11 | Combines *Beverages* (8) + *Milkshakes* (3). Homepage markets *Thick Shakes*. |

---

## 3. Recommended Backend & API Architecture

Do **not** force Homepage and Menu into a single identical list. Instead, support **dual-surface category configuration** in Django so both remain 100% intact and independently manageable:

### Option Recommended: Unified `Category` Placement Controls + Homepage Card Metadata
1. **`catalog.Category` Fields**:
   - `name` & `slug` (Menu name, e.g., `Chicken & Wings`, or separate `Fried Chicken` & `Crispy Wings` if approved by client)
   - `image` (`ImageField` for Menu sidebar thumbnail)
   - `show_on_menu` (`BooleanField(default=True)`) + `menu_sort_order` (`IntegerField`)
   - `is_active` (`BooleanField`)
2. **`content.HomepageCategoryCard` (Dedicated 8-Card Showcase Model linking to a `Category` or `sub_category` filter!)**:
   - `title_line_1` (`HOT`, `CRISPY`, `THICK`, etc.)
   - `title_line_2` (`SANDWICHES`, `WINGS`, `SHAKES`, etc.)
   - `full_name` (Accessibility / aria label)
   - `target_category` (FK to `catalog.Category`)
   - `target_sub_category` (Optional filter, e.g., clicking `CRISPY WINGS` filters `?category=chicken&sub_category=Chicken+Wings`, while clicking `FRIED CHICKEN` filters Legs & Thighs + Nuggets — OR maps cleanly once Wings & Fried Chicken are unmerged!)
   - `card_image` (`ImageField(upload_to='categories/')`)
   - `display_order` (`IntegerField`)
   - `is_visible` (`BooleanField(default=True)`)

### Endpoints
- `GET /api/catalog/categories/` -> Returns visible **Menu Categories** ordered by `menu_sort_order`.
- `GET /api/catalog/homepage-categories/` -> Returns all **8 visible Homepage Category Cards** ordered by `display_order`, with uploaded media URLs and filter targets.

> **Strict Preservation Mandate**: Preserve ALL **8 Homepage Category Cards** (`FeaturedSection.tsx`) and ALL **7 Menu Categories** (`categories.json` / `catalog.Category`) independently. **Do NOT merge categories or alter the existing 7-category catalog schema/data** without explicit approval. Both surfaces must remain separately configurable in Django Admin:
> - **Menu Page (`GET /api/catalog/categories/`)**: Serves the exact **7 existing Menu Categories** (`Hot Sandwiches`, `Burgers`, `Chicken & Wings`, `Fish & Seafood`, `Rice Bowls & Salads`, `Sides & Extras`, `Beverages & Shakes`).
> - **Homepage (`GET /api/catalog/homepage-categories/`)**: Serves the exact **8 Homepage Poster Cards** (`HOT SANDWICHES`, `SMASH BURGERS`, `FRIED CHICKEN`, `CRISPY SEAFOOD`, `RICE BOWLS`, `CRISPY WINGS`, `CRISPY FRIES`, `THICK SHAKES`), where each card can map either to a Menu Category (`sandwiches`, `burgers`, `fish`) OR a `Category` + optional `sub_category` filter (e.g., `FRIED CHICKEN` -> `category=chicken` Wings excluded via sub-category/search, `CRISPY WINGS` -> `category=chicken` + `sub_category=Chicken Wings`, `RICE BOWLS` -> `bowls-salads`, `CRISPY FRIES` -> `sides-extras`, `THICK SHAKES` -> `beverages`) — preserving both 8 and 7 independently without touching existing catalog categories!
