# 09. Product & Admin Management (Django Admin + Jazzmin)

## 1. Overview
The Hoagy House Chicago administrative interface serves as the back-of-house operating system for kitchen staff, shift managers, and restaurant ownership. Built on Django's battle-tested admin engine and themed with **Django-Jazzmin**, it delivers a responsive, dark-mode dashboard tailored for restaurant speed and simplicity.

---

## 2. Jazzmin Theme Configuration & Navigation
The admin configuration provides dedicated, high-contrast sections designed for quick tablet and desktop access in a busy kitchen environment.

### 2.1 Navigation Architecture
- **Kitchen Console**:
  - Live Order Queue (`apps.orders.Order`)
  - Order Items & Modifier Audit (`apps.orders.OrderItem`)
- **Menu Engineering**:
  - Categories (`apps.catalog.Category`)
  - Menu Items / Products (`apps.catalog.Product`)
  - Modifier Groups (`apps.catalog.ModifierGroup`)
  - Modifier Options (`apps.catalog.ModifierOption`)
- **Promotions & Marketing**:
  - Discount Coupons (`apps.cart.Coupon`)
  - Homepage Announcements & Banners (`apps.content.Announcement`)
- **Customers & Users**:
  - Customer Accounts (`apps.authentication.CustomUser`)
  - Saved Delivery Addresses (`apps.authentication.SavedAddress`)
- **Financial Audit**:
  - Payment Transactions (`apps.payments.PaymentTransaction`)

---

## 3. The Kitchen "86-List" (1-Click Out-of-Stock Toggle)
In restaurant terminology, **"86"** means an item or ingredient is depleted and cannot be sold.
- **Problem**: When the kitchen runs out of *French Hoagy Rolls* or *Catfish Fillets* on a busy Friday night, staff need to disable them immediately without navigating through complex submenus.
- **Solution**:
  1. `list_editable = ('is_available',)` configured on `ProductAdmin` and `ModifierOptionAdmin`.
  2. Kitchen staff can toggle checkboxes directly on the list view and click **Save**.
  3. Bulk Actions: *"Mark selected items 86 (Out of Stock)"* and *"Mark selected items In Stock"*.
  4. Instant Cache Invalidation: Toggling triggers a cache refresh so the customer frontend reflects the sold-out status within seconds.

---

## 4. Modifier Group Builder
Managing complex food options is streamlined via Django Admin Inlines:
- **`ModifierOptionInline`**: Embedded inside `ModifierGroupAdmin`, allowing managers to add, reorder, price, and toggle options (e.g. *Sweet Peppers $0.00*, *Hot Giardiniera $0.00*, *Extra Angus Patty $3.50*).
- **Product Association**: A tabbed Many-to-Many through-table lets managers link a modifier group (e.g. "Bread Selection") to an entire category of sandwiches with a single action.

---

## 5. Live Kitchen Order Console
The `OrderAdmin` is customized specifically for order fulfillment:
- **Color-Coded Status Badges**:
  - `RECEIVED`: Yellow pill (Awaiting kitchen confirmation).
  - `CONFIRMED`: Blue pill (Payment verified, queued for prep).
  - `PREPARING`: Purple pill (Currently on the grill/fryer).
  - `READY`: Green pill (Packaged, waiting for pickup or driver).
  - `OUT_FOR_DELIVERY`: Teal pill (Driver in transit).
  - `COMPLETED`: Slate pill (Fulfillment finished).
  - `CANCELLED`: Red pill (Voided or refunded).
- **Fast Filter Sidebar**:
  - Filter by Fulfillment Type (`PICKUP` vs `DELIVERY`).
  - Filter by Active Orders vs Historical Orders.
  - Quick date ranges (Today's Orders, Yesterday, This Week).
- **Customer Contact Shortcuts**:
  - Click-to-call phone links on every order row.
  - Delivery address with direct one-click link to Google Maps for delivery drivers.
