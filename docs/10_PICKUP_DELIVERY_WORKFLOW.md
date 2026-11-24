# 10. Pickup & 3-Mile Delivery Workflow Specification

## 1. Store Location & Delivery Zone Anchor
- **Restaurant Address**: `7116 S Yates Blvd, Chicago, IL 60649`
- **Neighborhood**: South Shore, Chicago, Illinois
- **Exact Coordinates**:
  - **Latitude**: `41.7656° N` (`41.765630`)
  - **Longitude**: `-87.5663° W` (`-87.566270`)
- **Delivery Boundary Mandate**: Delivery is strictly capped at **3.0 miles**. Any address beyond 3.0 miles is rejected by the backend.

---

## 2. Geocoding & Distance Calculation Engineering Comparison

To enforce the 3-mile delivery constraint reliably, four architectural approaches were evaluated:

| Approach | Latency | Financial Cost | Precision / Behavior | Recommendation |
| :--- | :--- | :--- | :--- | :--- |
| **A. Mathematical Haversine Formula** (Direct Great-Circle) | $< 1\text{ ms}$ (Local CPU) | **$0.00 (Free)** | Calculates straight-line "as-the-crow-flies" radius. Uniform circular boundary around 7116 S Yates. | **Primary Local Baseline & Fallback** |
| **B. Google Maps Geocoding API + Haversine** | $\approx 80\text{–}150\text{ ms}$ | Free tier covers 28,500 calls/mo ($5/1,000 calls after) | Normalizes raw user street strings into verified coordinates; applies Haversine boundary check. | **Recommended Production Standard** |
| **C. Google Distance Matrix / Routes API** | $\approx 200\text{–}350\text{ ms}$ | $5.00–$10.00 per 1,000 calls | Calculates actual driving road mileage around South Shore traffic, one-way streets, and railroad tracks. | **Optional Premium Upgrade** (Requires confirmation on client API budget) |
| **D. Mapbox Geocoding & Matrix API** | $\approx 100\text{–}200\text{ ms}$ | 100,000 free requests/mo | Excellent geocoding and driving isochrones; independent of Google ecosystem. | **Strong Alternative** |

### Selected Hybrid Strategy:
1. **Frontend**: Address autocomplete / geocoding pinpoints latitude and longitude.
2. **Backend**: 
   - Backend never trusts frontend coordinates.
   - Address is verified via geocoding service.
   - Distance from `(41.7656, -87.5663)` is computed.
   - If distance $> 3.0$ miles, reject order with `OUT_OF_DELIVERY_ZONE` error code.

---

## 3. The 3.0-Mile Delivery Zone Analysis (South Shore Chicago)

### Neighborhoods Within Zone ($\le 3.0$ miles):
- **South Shore** (60649) — Core neighborhood ($0.0\text{–}1.2\text{ miles}$).
- **Jackson Park Highlands** (60649) — ($0.5\text{–}1.0\text{ miles}$).
- **Woodlawn** (60637) — ($1.5\text{–}2.5\text{ miles}$).
- **South Chicago** (60617) — ($1.2\text{–}2.4\text{ miles}$).
- **Park Manor / Grand Crossing** (60619) — ($1.8\text{–}2.8\text{ miles}$).
- **Hyde Park (Southern Portion)** (60615) — ($\approx 2.5\text{–}3.0\text{ miles}$).

### Areas Outside Zone ($> 3.0$ miles):
- **Kenwood** ($> 3.8\text{ miles}$)
- **Chatham South** ($> 3.5\text{ miles}$)
- **Bridgeport / Bronzeville** ($> 5.5\text{ miles}$)
- **Downtown / The Loop** ($> 8.5\text{ miles}$)

---

## 4. Dual Fulfillment Workflows

```mermaid
flowchart TD
    Start(["Customer Starts Order"]) --> Choice{"Selects Fulfillment"}
    
    %% PICKUP PATH
    Choice -- "PICKUP" --> PickDetails["Enter Customer Name, Phone, Email"]
    PickDetails --> PickFee["Delivery Fee = $0.00"]
    PickFee --> PickPay["Clover Payment Processing"]
    PickPay --> PickConfirm["Order Confirmed: HH-2610-XXXX"]
    PickConfirm --> PickPrep["Kitchen Preps (15-20 min)"]
    PickPrep --> PickReady["Status: READY FOR PICKUP"]
    PickReady --> PickNotice["SMS / Screen Notice: Come to counter at 7116 S Yates Blvd"]

    %% DELIVERY PATH
    Choice -- "DELIVERY" --> DelivAddr["Enter Street Address, Apt, Chicago Zip"]
    DelivAddr --> GeoCheck{"Distance from 7116 S Yates <= 3.0 Miles?"}
    GeoCheck -- "No (> 3.0 mi)" --> Reject["HTTP 400: Out of Delivery Zone. Switch to In-Store Pickup."]
    Reject --> Choice
    GeoCheck -- "Yes (<= 3.0 mi)" --> DelivFee["Delivery Fee = $3.99"]
    DelivFee --> DelivPay["Clover Payment Processing"]
    DelivPay --> DelivConfirm["Order Confirmed: HH-2610-XXXX"]
    DelivConfirm --> DelivPrep["Kitchen Preps (20-30 min)"]
    DelivPrep --> DelivDispatch["Status: OUT FOR DELIVERY (Driver dispatched)"]
    DelivDispatch --> DelivDelivered["Delivered to Customer Doorstep"]
```

---

## 5. Pricing & Tax Mechanics
- **Delivery Fee**: Fixed `$3.99` across all validated delivery addresses.
- **Municipal Tax**: **10.25%** applied to food subtotal.
- **Delivery Fee Taxability**: In the State of Illinois and City of Chicago, freight/delivery fees delivered by third-party or separate delivery charges are typically handled per Illinois Department of Revenue guidelines (delivery fee excluded from food beverage tax when separately stated, or taxed per municipal classification). Our engine supports both via configurable tax flags.
- **Tip Distribution**: 100% of customer tip amounts are allocated directly to restaurant delivery drivers and staff.
