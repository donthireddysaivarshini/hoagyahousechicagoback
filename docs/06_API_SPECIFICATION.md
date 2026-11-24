# 06. REST API Specification & Contract

## 1. Overview
This specification details the REST API endpoints provided by the Hoagy House Django backend. The design directly mirrors and extends the contract established in the frontend service layer (`src/services/api.ts`).

- **Base URL**: `/api`
- **Content Type**: `application/json`
- **Error Format Standard**: RFC 7807 Problem Details compliant or DRF standard error structure.

---

## 2. Public Catalog Endpoints

### 2.1 Get Active Categories
- **Endpoint**: `GET /api/catalog/categories/`
- **Auth**: None (Public)
- **Response**: `200 OK`
```json
[
  {
    "id": 1,
    "name": "Sandwiches",
    "slug": "sandwiches",
    "description": "Authentic Chicago sweet steaks, phillys, and hoagies.",
    "imageUrl": "/images/categories/sandwiches.jpg",
    "displayOrder": 1,
    "itemCount": 18
  },
  {
    "id": 2,
    "name": "Burgers",
    "slug": "burgers",
    "description": "100% Angus beef and seasoned turkey patties.",
    "imageUrl": "/images/categories/burgers.jpg",
    "displayOrder": 2,
    "itemCount": 12
  }
]
```

### 2.2 Get Menu Products
- **Endpoint**: `GET /api/catalog/products/`
- **Auth**: None (Public)
- **Query Parameters**:
  - `category`: Category slug filter (e.g. `sandwiches`)
  - `search`: Keyword search
  - `is_available`: Boolean filter (defaults to active items)
- **Response**: `200 OK`
```json
[
  {
    "id": 101,
    "name": "Famous Chicago Sweet Steak",
    "slug": "famous-chicago-sweet-steak",
    "category": "sandwiches",
    "price": "$11.99",
    "numericPrice": 11.99,
    "details": "Thinly sliced ribeye steak tossed in our signature sweet sauce, grilled onions, provolone cheese on a warm hoagy roll.",
    "image": "/images/menu/sweet-steak.jpg",
    "isAvailable": true,
    "isPopular": true,
    "modifierGroups": [
      {
        "id": 1,
        "name": "Choice of Bread / Roll",
        "isRequired": true,
        "minRequired": 1,
        "maxAllowed": 1,
        "options": [
          { "id": 11, "name": "French Hoagy Roll", "priceAdjustment": 0.00, "isAvailable": true },
          { "id": 12, "name": "Warm Pita", "priceAdjustment": 0.00, "isAvailable": true },
          { "id": 13, "name": "Toasted Garlic Brioche", "priceAdjustment": 0.75, "isAvailable": true }
        ]
      },
      {
        "id": 2,
        "name": "Peppers & Toppings",
        "isRequired": false,
        "minRequired": 0,
        "maxAllowed": 3,
        "options": [
          { "id": 21, "name": "Sweet Peppers", "priceAdjustment": 0.00, "isAvailable": true },
          { "id": 22, "name": "Hot Giardiniera", "priceAdjustment": 0.00, "isAvailable": true },
          { "id": 23, "name": "Grilled Jalapeños", "priceAdjustment": 0.00, "isAvailable": true }
        ]
      },
      {
        "id": 3,
        "name": "Extra Meats & Cheeses",
        "isRequired": false,
        "minRequired": 0,
        "maxAllowed": 5,
        "options": [
          { "id": 31, "name": "Provolone Cheese (+$1.00)", "priceAdjustment": 1.00, "isAvailable": true },
          { "id": 32, "name": "Melted Cheddar (+$1.00)", "priceAdjustment": 1.00, "isAvailable": true },
          { "id": 33, "name": "Extra Philly Meat (+$3.50)", "priceAdjustment": 3.50, "isAvailable": true }
        ]
      }
    ]
  }
]
```

---

## 3. Cart & Calculation Endpoints

### 3.1 Calculate Cart Pricing & Validate Boundary
- **Endpoint**: `POST /api/cart/calculate/`
- **Auth**: None (Public / Optional Session)
- **Request Body**:
```json
{
  "fulfillmentType": "DELIVERY",
  "couponCode": "WELCOME10",
  "deliveryAddress": {
    "street": "7300 S Shore Dr",
    "apt": "Apt 4B",
    "city": "Chicago",
    "state": "IL",
    "zipCode": "60649"
  },
  "items": [
    {
      "productId": 101,
      "quantity": 2,
      "selectedModifierOptionIds": [13, 22, 33]
    }
  ]
}
```
- **Response (200 OK - Valid)**:
```json
{
  "valid": true,
  "fulfillmentType": "DELIVERY",
  "deliveryDistanceMiles": 1.12,
  "maxAllowedMiles": 3.0,
  "summary": {
    "subtotal": 32.48,
    "discountAmount": 3.25,
    "subtotalAfterDiscount": 29.23,
    "taxRate": 0.1025,
    "taxAmount": 3.00,
    "deliveryFee": 3.99,
    "suggestedTips": [2.00, 3.00, 5.00],
    "defaultTip": 3.00,
    "grandTotal": 39.22
  },
  "warnings": []
}
```
- **Response (400 Bad Request - Out of Delivery Zone)**:
```json
{
  "valid": false,
  "errorCode": "OUT_OF_DELIVERY_ZONE",
  "message": "The provided address is 4.8 miles away. Hoagy House delivery is strictly limited to 3.0 miles from 7116 S Yates Blvd.",
  "calculatedDistanceMiles": 4.8,
  "maxAllowedMiles": 3.0,
  "suggestedAction": "SWITCH_TO_PICKUP"
}
```

---

## 4. Checkout & Order Creation

### 4.1 Create Pending Order
- **Endpoint**: `POST /api/cart/checkout-order/`
- **Auth**: None (Supports Guest or JWT Authenticated)
- **Request Body**:
```json
{
  "fulfillmentType": "DELIVERY",
  "customer": {
    "fullName": "Marcus Johnson",
    "email": "marcus.j@example.com",
    "phone": "(773) 555-0199"
  },
  "deliveryAddress": {
    "street": "7300 S Shore Dr",
    "apt": "Apt 4B",
    "city": "Chicago",
    "state": "IL",
    "zipCode": "60649",
    "notes": "Gate code #4412"
  },
  "tipAmount": 3.00,
  "couponCode": "WELCOME10",
  "items": [
    {
      "productId": 101,
      "quantity": 2,
      "selectedModifierOptionIds": [13, 22, 33],
      "specialInstructions": "Extra sweet sauce on the side please"
    }
  ]
}
```
- **Response (201 Created)**:
```json
{
  "orderId": 482,
  "orderNumber": "HH-2610-8F92",
  "status": "RECEIVED",
  "paymentStatus": "PENDING",
  "totalAmount": 39.22,
  "amountCents": 3922,
  "currency": "USD",
  "createdAt": "2026-10-30T14:30:00Z"
}
```

---

## 5. Clover Payment Processing

### 5.1 Get Payment Public Configuration
- **Endpoint**: `GET /api/payments/config/`
- **Auth**: None (Public)
- **Response**: `200 OK`
```json
{
  "provider": "CLOVER",
  "environment": "SANDBOX",
  "cloverAppId": "SANDBOX_APP_ID_HOAGY",
  "cloverMerchantId": "RBTV5BG94XV61",
  "sdkScriptUrl": "https://checkout.clover.com/sdk.js"
}
```

### 5.2 Execute Payment Charge
- **Endpoint**: `POST /api/payments/charge/`
- **Auth**: None (Order Owner / Session Token)
- **Request Body**:
```json
{
  "orderId": 482,
  "orderNumber": "HH-2610-8F92",
  "paymentToken": "clv_1A2B3C4D5E6F7G",
  "idempotencyKey": "idem_482_1730298600"
}
```
- **Response (200 OK - Payment Success)**:
```json
{
  "success": true,
  "orderNumber": "HH-2610-8F92",
  "paymentStatus": "PAID",
  "orderStatus": "CONFIRMED",
  "transactionId": "tx_clover_998877",
  "amountPaid": 39.22,
  "cardSummary": {
    "brand": "VISA",
    "last4": "4242"
  },
  "estimatedReadyTime": "2026-10-30T15:05:00Z",
  "message": "Payment processed successfully. Your order is confirmed!"
}
```
- **Response (402 Payment Required - Card Error)**:
```json
{
  "success": false,
  "errorCode": "CARD_DECLINED",
  "message": "Your card was declined by the issuer. Please check details or try another card.",
  "declineReason": "insufficient_funds"
}
```

---

## 6. Order Tracking & Customer Profile

### 6.1 Order Status & Timeline
- **Endpoint**: `GET /api/orders/{order_number}/`
- **Auth**: None (Public with matching email/phone verification parameter) or Customer JWT
- **Response (200 OK)**:
```json
{
  "orderNumber": "HH-2610-8F92",
  "orderStatus": "PREPARING",
  "fulfillmentType": "DELIVERY",
  "timeline": [
    { "status": "RECEIVED", "time": "2026-10-30T14:30:00Z", "completed": true },
    { "status": "CONFIRMED", "time": "2026-10-30T14:31:05Z", "completed": true },
    { "status": "PREPARING", "time": "2026-10-30T14:35:00Z", "completed": true },
    { "status": "OUT_FOR_DELIVERY", "time": null, "completed": false },
    { "status": "COMPLETED", "time": null, "completed": false }
  ],
  "estimatedReadyTime": "2026-10-30T15:05:00Z",
  "storePhone": "(773) 555-0100",
  "storeAddress": "7116 S Yates Blvd, Chicago, IL 60649"
}
```

### 6.2 Customer Saved Addresses
- `GET /api/addresses/`: List saved addresses for authenticated user (maximum 3).
- `POST /api/addresses/`: Save a new validated delivery address.
- `DELETE /api/addresses/{id}/`: Remove a saved address.
