# 11. Order Management & Lifecycle Workflow

## 1. Overview
The Hoagy House Chicago order management system enforces a strict finite state machine (FSM). It decouples the **Payment Transaction State** from the **Kitchen Fulfillment State** to ensure complete financial and operational clarity.

---

## 2. Finite State Machine (FSM)

### 2.1 State Separation Matrix
```mermaid
stateDiagram-v2
    direction LR

    state "Payment Lifecycle" as Payment {
        [*] --> PENDING_PAYMENT
        PENDING_PAYMENT --> PAID : Card Charge Succeeded
        PENDING_PAYMENT --> FAILED : Card Declined / Timeout
        PAID --> REFUNDED : Manager Authorized Refund
    }

    state "Order Fulfillment Lifecycle" as Fulfillment {
        [*] --> RECEIVED
        RECEIVED --> CONFIRMED : Payment Verified
        CONFIRMED --> PREPARING : Kitchen Starts Ticket
        PREPARING --> READY_FOR_PICKUP : Food Bagged (Pickup)
        PREPARING --> OUT_FOR_DELIVERY : Driver Dispatched (Delivery)
        READY_FOR_PICKUP --> COMPLETED : Customer Collected
        OUT_FOR_DELIVERY --> COMPLETED : Delivered to Address
        CONFIRMED --> CANCELLED : Void / Emergency Cancel
        RECEIVED --> CANCELLED : Abandoned / Declined
    }
```

---

## 3. Order States & Transition Rules

| State | Responsible Party | Description & Trigger | Customer View |
| :--- | :--- | :--- | :--- |
| **`RECEIVED`** | System | Order record created in database; awaiting payment capture. | *"Processing your order..."* |
| **`CONFIRMED`** | System / Clover | Clover charge successfully authorized and captured. Order ticket sent to kitchen. | *"Order confirmed! We've received your ticket."* |
| **`PREPARING`** | Kitchen Cook | Line cook starts grilling steak, slicing rolls, or frying wings. | *"Your hoagy is being freshly prepared on the grill."* |
| **`READY_FOR_PICKUP`** | Expeditor | (Pickup only) Order is packaged with napkins, sauces, and labeled with order number. | *"Your order is ready! Pick up at 7116 S Yates Blvd."* |
| **`OUT_FOR_DELIVERY`** | Driver | (Delivery only) Driver has picked up bag and is in transit to address. | *"Driver is on the way to your address."* |
| **`COMPLETED`** | Staff / System | Food handed over to customer or confirmed delivered. | *"Order completed. Enjoy your meal!"* |
| **`CANCELLED`** | Manager | Order voided due to customer request, out of stock, or payment failure. | *"Order has been cancelled."* |

---

## 4. Kitchen Order Ticket Format (KOT)
Every confirmed order generates a standard structured ticket displayed on the Kitchen Console and suitable for thermal printing (ESC/POS 80mm format):

```
================================================
           HOAGY HOUSE CHICAGO
        7116 S Yates Blvd, Chicago
           Tel: (773) 555-0100
================================================
ORDER:  HH-2610-8F92
DATE:   OCT 30, 2026 - 02:35 PM
TYPE:   ** DELIVERY ** (1.1 MILES)
------------------------------------------------
CUSTOMER: Marcus Johnson
PHONE:    (773) 555-0199
ADDRESS:  7300 S Shore Dr, Apt 4B
NOTES:    Gate code #4412
================================================
QTY   ITEM / MODIFIERS                    PRICE
------------------------------------------------
 2x   FAMOUS CHICAGO SWEET STEAK         $23.98
      - Bread: Toasted Garlic Brioche (+$1.50)
      - Peppers: Hot Giardiniera
      - Extra: Extra Philly Meat (+$7.00)
      * Note: Extra sweet sauce on side

 1x   CRISPY PERCH FILLET DINNER         $13.99
      - Sauce: House Mild BBQ
      - Side: Golden Shoestring Fries

 2x   CAN SODA - MYSTIC LEMONADE          $4.00
------------------------------------------------
SUBTOTAL:                                $50.47
DISCOUNT (WELCOME10):                    -$5.05
TAX (10.25% Chicago):                     $4.66
DELIVERY FEE:                             $3.99
TIP:                                      $5.00
------------------------------------------------
TOTAL PAID:                              $59.07
PAID VIA: CLOVER VISA (...4242)
================================================
           ** 100% PORK FREE **
```

---

## 5. Duplicate Prevention & Anti-Spam Architecture
1. **Idempotency Keying**: Unique idempotency token sent from frontend prevents double-submissions if customer double-clicks "Pay".
2. **Atomic Inventory Locks**: Database row locking prevents over-submitting items with limited daily prep batches.
3. **Cardholder Rate Limiting**: Limit of 3 failed charge attempts per IP address per 10-minute window to block card-testing bots.
