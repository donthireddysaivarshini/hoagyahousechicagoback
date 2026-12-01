# Database Migration & Rollback Strategy — Hoagy House Chicago

## 1. Current Database Baseline (Verified Live State)
As inspected on the current local SQLite database (`backend/db.sqlite3`):
- **`authentication.CustomUser`**: `1` record (`admin@hoagyhouse.com`) + `SavedAddress` (`0` records)
- **`catalog.Category`**: `7` active menu categories
- **`catalog.Product`**: `80` unique products
- **`catalog.ModifierGroup`**: `5` groups + `ModifierOption` options
- **`cart.Coupon`**: `4` promotional coupon records
- **`orders.ApplicationOrder`**: `0` records (and `PaymentAttempt`: `0`)

**Baseline Migrations Already Applied**:
- `authentication/migrations/0001_initial.py`
- `catalog/migrations/0001_initial.py`, `0002_alter_modifiergroup_options_and_more.py`
- `cart/migrations/0001_initial.py`, `0002_coupon.py`
- `orders/migrations/0001_initial.py`, `0002_alter_applicationorder_options_and_more.py`
- `payments/migrations/0001_initial.py`, `0002_alter_paymentattempt_options_and_more.py`

> **Zero-Data-Loss Mandate**: No migration in Phases 1–8 may wipe, truncate, rename destructively, or reset existing `CustomUser`, `Category`, `Product`, `Coupon`, or `ApplicationOrder` rows.

---

## 2. Safe Migration Pattern: Expand -> Backfill -> Contract

All schema changes will follow a **non-destructive three-stage pattern**:

1. **Stage A — Expand (Additive & Nullable)**:
   - Add new models (`ProductImage`, `ProductVariant`, `ProductModifierGroup`, `HomepageHero`, `HomepageCategoryCard`, `ApplicationOrderItemModifier`) and add new fields as `null=True, blank=True` or with safe defaults (e.g., `Product.image`, `Product.short_description`, `Product.highlights = list`, `Category.homepage_image`).
   - Existing legacy columns (`Product.img`, `Category.icon`, `clover_id`, `ApplicationOrderItem.modifiers_summary`) stay intact during Stage A & B.
2. **Stage B — Idempotent Backfill (`RunPython`)**:
   - Every data migration checks existence (`get_or_create`, `.filter(...).exists()`) so running migrations twice never duplicates rows.
   - **Media Backfill**: Management command copies static assets into `backend/media/` and populates `Product.image` / `Category.image` ONLY when `image` is empty, preserving legacy `img`/`icon` text values untouched as fallback.
   - **Variants Backfill**: Creates default `ProductVariant` rows from existing `Product.price_cents` and slash-separated `price_str` (`$9.99 / $14.99`) without altering `Product.id` or `Product.slug`.
   - **Categories Backfill**: Populates the 8 `HomepageCategoryCard` records from the exact `FeaturedSection.tsx` layout without touching or merging the 7 `catalog.Category` records.
   - **Order Snapshots**: Leaves existing `ApplicationOrderItem.modifiers_summary` intact while writing `ApplicationOrderItemModifier` rows for all new checkouts.
3. **Stage C — Contract (Only After Explicit Verification & Approval)**:
   - Never drop columns (`clover_id`, `img`, `icon`) automatically in Phase 1–7. Hide unused fields from Django Admin (`exclude` / `readonly_fields`) first, and remove obsolete DB columns only in a dedicated approved cleanup migration.

---

## 3. Pre-Migration Backup Protocol

Before running `python manage.py migrate` in any phase:
1. **Development (SQLite)**:
   ```powershell
   Copy-Item backend\db.sqlite3 "backend\db.sqlite3.pre_phase_<N>_$(Get-Date -Format 'yyyyMMdd_HHmmss').bak"
   ```
   *(Already proven with existing `backend/db.sqlite3.bak` baseline snapshot).*
2. **Staging / Production (PostgreSQL)**:
   ```bash
   pg_dump -Fc --no-owner -U hoagy_user hoagy_db > backups/hoagy_pre_phase_${PHASE}_$(date +%Y%m%d_%H%M%S).dump
   ```
3. **Media Directory Snapshot**:
   ```bash
   tar -czf backups/media_pre_phase_${PHASE}_$(date +%Y%m%d_%H%M%S).tar.gz backend/media/
   ```

---

## 4. Per-Migration Reversibility & Verification Checklist

Every `migrations.RunPython(forward_fn, reverse_fn)` MUST define an explicit `reverse_fn` (`migrations.RunPython.noop` only when safe, or targeted cleanup that deletes only records tagged/created by that migration without touching user data).

| Migration Risk | Prevention Rule | Rollback Procedure |
| :--- | :--- | :--- |
| **Schema failure mid-migration** | Wrap data migrations in atomic transactions; test migration forward & backward (`migrate app prev` -> `migrate app latest`) on a cloned test DB before touching `db.sqlite3`. | 1. Stop Django/Gunicorn.<br/>2. Run `python manage.py migrate <app> <previous_migration_name>`.<br/>3. If partial SQLite corruption or destructive seed occurred, restore `db.sqlite3` from `pre_phase_<N>.bak`. |
| **Broken API serializer on new null fields** | All serializers must guard `None` / empty relations cleanly (e.g. return fallback `img` if `image` is empty; compute price from `Product.price_cents` if `variants` is empty). | Instant hotfix or `git revert <commit>` + reload workers without touching DB. |
| **Duplicate order numbers or cart errors** | Keep `ApplicationOrder.order_number` unique & generated only when blank; never alter past `ApplicationOrderItem` `line_total_cents`. | Orders remain 100% intact across schema upgrades and rollbacks. |
