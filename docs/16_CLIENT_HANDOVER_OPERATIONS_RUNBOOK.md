# 16. Client Handover & Daily Operations Runbook

## Hoagy House Chicago — Kitchen & Management Guide
**Location**: 7116 S Yates Blvd, Chicago, IL 60649  
**Dietary Guarantee**: 100% Halal Beef & Turkey — Strictly No Pork

---

## 1. Kitchen Staff Quick-Start Cheat Sheet

### 1.1 Logging Into the Kitchen Console
1. Open Chrome or tablet browser to `/admin/` (locally: `http://127.0.0.1:8001/admin/`).
2. Sign in with staff or manager credentials.
3. Click **"Live Kitchen Orders"** in the top dark header bar.

### 1.2 Processing Incoming Orders (Order Lifecycle)
Orders appear automatically once Clover confirms payment (`CONFIRMED` blue badge).
1. **Review Ticket**: Click the order number (e.g. `HH-2612-4A91`) and expand **"Kitchen Order Ticket (KOT)"** to see exact bread, peppers, extras, and customer notes.
2. **Start Cooking**: Select order(s) and run bulk action **`🔥 Mark as Preparing (In Kitchen)`**.
3. **Packaged / Dispatched**:
   - **Store Pickup**: Run **`📦 Mark as Ready for Pickup / Dispatch`** -> moves to `READY_FOR_PICKUP`.
   - **Local Delivery**: Run the same action -> moves to `OUT_FOR_DELIVERY` (only orders within **3.0 miles** are accepted at checkout).
4. **Handed Off / Delivered**: Run **`✅ Mark as Completed (Fulfilled)`**.

### 1.3 Instant Kitchen "86-List" (Marking Items Sold Out)
If an item runs out during rush hour:
1. Click **"Menu Catalog"** in the top bar (or navigate to **Catalog -> Products**).
2. Uncheck **In stock** directly in the table row and click **Save** at the bottom.
3. That item immediately disappears from customer ordering until re-checked.

---

## 2. Store Manager & Owner Operations

### 2.1 Creating & Managing Promo Coupons
1. Navigate to **Cart -> Coupons**.
2. Click **Add Coupon**.
3. Enter uppercase code (e.g., `SOUTHSIDE15`), discount type (`PERCENT` or `FIXED`), minimum order subtotal in cents (e.g., `2500` = `$25.00`), and toggle **Is active**.

### 2.2 Financial Reconciliation (Django vs. Clover)
Because **Clover serves exclusively as the card processor**:
1. Open **Payments -> Payment Transactions** in Django Admin to inspect every `clover_charge_id`, `card_brand`, `card_last4`, and `amount_display`.
2. Match `clover_charge_id` directly against the **Clover Merchant Dashboard -> Transactions** report for daily batch settlement audits.
3. All Chicago meal taxes (**10.25%**) and `$3.99` local delivery fees are itemized cleanly on every order record for accounting exports.

---

## 3. Production Go-Live Checklist
- [ ] Set `DEBUG=False` and strong 64-char `DJANGO_SECRET_KEY` in `.env`.
- [ ] Switch `CLOVER_ENV=production`, `CLOVER_ECOMMERCE_API_URL=https://scl.clover.com`, and live Clover tokens.
- [ ] Configure PostgreSQL database & run `python manage.py migrate` + `python manage.py collectstatic`.
- [ ] Start Gunicorn via `backend/deploy/gunicorn.conf.py` behind `backend/deploy/nginx.conf` with TLS/SSL certificates.
