# 14. Client Pending Decisions & Technical Trade-offs

## 1. Overview
Before initiating implementation code in Phase 1, the engineering team has identified **eight (8) core business, operational, and financial decisions** that require review and formal confirmation by Hoagy House Chicago restaurant ownership.

---

## 2. Decision Matrix for Client Leadership

### Decision 1: Delivery Distance Engine (Straight-Line Radius vs. Actual Driving Distance)
- **Context**: The restaurant requires a strict **3-mile delivery radius** from `7116 S Yates Blvd`.
- **Option A (Recommended)**: **Straight-Line Geodesic (Haversine Formula)**
  - *Pros*: Zero third-party API costs; instantaneous execution ($< 1\text{ ms}$); reliable circular buffer that covers all of South Shore, Woodlawn, and South Chicago.
  - *Cons*: On rare occasions, a driving route might be 3.4 road miles even if the straight-line distance is 2.9 miles due to train tracks or one-way avenues.
- **Option B**: **Google Routes / Distance Matrix API (Road Network Distance)**
  - *Pros*: Measures exact street driving turns and real-time transit distance.
  - *Cons*: Costs $5.00–$10.00 per 1,000 route checks; adds 250ms latency to checkout; requires billing setup on Google Cloud.
- **Client Recommendation**: Launch with **Option A (Haversine)** with backend address validation; upgrade to Option B later if drivers report route discrepancies.

---

### Decision 2: Delivery Fee Structure
- **Context**: Current frontend is set to a fixed `$3.99` delivery fee.
- **Option A (Recommended)**: **Flat $3.99 Delivery Fee** across the entire 3.0-mile zone.
  - *Pros*: Simple, transparent, familiar to local customers.
- **Option B**: **Distance-Tiered Delivery Fee**
  - `$2.99` for $\le 1.0\text{ mile}$ (immediate South Shore neighborhood).
  - `$4.99` for $1.0\text{–}3.0\text{ miles}$.
- **Option C**: **Free Delivery on Orders Over $35+**
  - *Pros*: Incentivizes higher average order value (AOV).
- **Client Action Required**: Confirm if Flat `$3.99` is approved, or if free delivery thresholds should be introduced.

---

### Decision 3: Minimum Order Subtotal for Delivery
- **Context**: Delivering small items (e.g., a single $2.00 canned soda or $4.00 fries) is financially unprofitable when accounting for driver labor and packaging.
- **Option A (Recommended)**: Set a **$15.00 Minimum Order Subtotal** for delivery orders (no minimum for in-store pickup).
- **Option B**: No minimum order limit.
- **Client Action Required**: Confirm minimum delivery order threshold (e.g., $15.00 or $12.00).

---

### Decision 4: In-Store Payment (Pay-at-Pickup / Cash on Pickup)
- **Context**: Some local South Shore customers prefer paying with cash or swiping their physical card at the restaurant counter.
- **Option A (Recommended)**: **Online Prepayment Only (Credit/Debit via Clover)**
  - *Pros*: Eliminates "no-show" abandoned food waste where a customer orders 4 hoagies and never arrives; 100% guaranteed revenue before food hits the grill.
- **Option B**: **Allow "Pay at Counter (Cash/Card)" for Pickup Orders**
  - *Pros*: Accommodates unbanked or cash-preferred neighborhood diners.
  - *Cons*: Risk of unpaid abandoned orders during rush hours.
- **Client Action Required**: Confirm whether online prepayment is mandatory or if pay-at-counter should be permitted for phone-verified customers.

---

### Decision 5: Order Cancellation & Cut-off Policy
- **Context**: Fast-food preparation begins within 2–5 minutes of ticket confirmation.
- **Option A (Recommended)**: **No Online Cancellations Once Ticket Reaches `PREPARING`**
  - Customers must call the restaurant directly at `(773) 555-0100` if they need to change or cancel an order. Only managers can authorize refunds in Django Admin.
- **Option B**: Automated 2-minute cancellation grace period button on screen.
- **Client Action Required**: Confirm cancellation cut-off policy.

---

### Decision 6: Kitchen Operating Hours & Off-Hours Ordering
- **Context**:
  - Monday – Saturday: 10:00 AM – 12:00 AM (Midnight)
  - Sunday: 10:00 AM – 11:00 PM
- **Question**: When a customer attempts to place an order at 1:30 AM:
  - **Option A (Strict)**: Disable ordering completely; display banner: *"We're currently closed. We reopen tomorrow at 10:00 AM."*
  - **Option B (Scheduled)**: Allow customer to place a **Scheduled Order** for the next business day (e.g., "Ready tomorrow at 11:30 AM").
- **Client Recommendation**: Option A for Phase 1 to avoid kitchen confusion; introduce scheduled orders in Phase 2.

---

### Decision 7: Kitchen Ticket Dispatch Method
- **Context**: How will the cook line and expeditor receive incoming online orders?
- **Option A (Included)**: **Live Web Dashboard (Django Admin + Jazzmin Console)** running on a tablet or screen mounted near the grill. Emits an audible chime/beep on new orders.
- **Option B**: **Physical Thermal Receipt Printer (80mm ESC/POS Star/Epson)** connected via local network or Bluetooth.
- **Option C**: **Instant Email & SMS Alert** dispatched to the manager's smartphone for every new order.
- **Client Action Required**: Confirm kitchen hardware preferences.

---

### Decision 8: Customer SMS Notifications (Twilio Integration)
- **Context**: Customers currently track orders via on-screen web status.
- **Option A**: On-screen live order tracking web page only (zero additional operational cost).
- **Option B**: Automated SMS notifications via Twilio (e.g. *"Your Hoagy House order #HH-2610 is hot and ready for pickup!"*) at $\approx \$0.0079\text{ per SMS}$.
- **Client Action Required**: Indicate if SMS text messaging should be configured.

---

### Decision 9: Inclusion of the 14 Cold "Hoagy Sandwich" Items (`COLD_HOAGY_SANDWICH_CATALOG_AUDIT.md`)
- **Context**: Page 2 of the printed restaurant menu lists 14 deli/cold sub sandwiches (`6 Inch` & `12 Inch` — *Hoagy Sub, Turkey, Ham, Salami, Roast Beef, Combo, Pastrami, Tuna, Chicken Breast, Gyros, Steak, BBQ, Veggie, Super Hoagy*) that are not in the current 80-product catalog.
- **Strict Rule**: **Do NOT auto-seed** these items into the database or frontend catalog without confirmation.
- **Client Action Required**: Confirm whether to include all 14 cold sandwiches, under which menu placement (`Hot Sandwiches` vs. separate), and confirm photos/pricing.

---

### Decision 10: Backend GitHub Remote URL Confirmation (Pre-Push Gate)
- **Context**: Running `git remote -v` in `backend/` currently returns **no configured remote**, whereas `HoagyHouseChicago/` has `origin` (`donthireddysaivarshini/hoagyahousechicago.git`) and `client` (`hoagyhousechicago-ux/hoagyhousechicagoclientfrontweb.git`).
- **Client Action Required**: Provide and confirm the exact target GitHub repository URL for `backend/` before any `git push` is executed.
