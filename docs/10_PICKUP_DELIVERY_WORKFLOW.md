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

### 2.1 Current Implementation Audit (`backend/apps/cart/services/geo.py`)
Inspecting `GeoDistanceEngine` currently in the backend:
- **Formula Used**: Pure mathematical **Haversine great-circle distance** (`R = 3958.8` miles) anchored at `(41.765630, -87.566270)` (`7116 S Yates Blvd`).
- **Coordinate Resolution Behavior**:
  1. If explicit `latitude` and `longitude` numbers are supplied in the payload, `haversine_distance_miles(lat, lon)` calculates exact straight-line miles and rejects any value `> 3.0` miles.
  2. If no coordinates are provided (as occurs when a customer enters only street text + ZIP in `CheckoutPage.tsx`), `resolve_coordinates()` checks **5 hardcoded South Side ZIP centroids** (`60649`, `60637`, `60617`, `60619`, `60615`):
     - If the ZIP matches one of those 5 codes, it uses that ZIP's center coordinate (even if the actual street address is near the far edge of `60619` or `60615` at ~3.3–3.8 miles away!).
     - If coordinates are still missing *and* the ZIP is in the fallback check, line 88 returns `(True, 1.5, "Estimated within delivery zone.")`. Any ZIP outside those 5 (even border streets just 2.9 miles away in neighboring ZIPs) returns `(False, 99.9, ...)`!
- **Gap**: Without address-level geocoding (`geopy` Nominatim/Google Maps Geocoding), ZIP centroid estimation treats a whole postal zone as a single point rather than validating exact street coordinates.

### 2.2 Straight-Line (Haversine) vs. Actual Driving Distance
| Factor | Straight-Line (Haversine Great-Circle) | Actual Driving Distance (Road Routing / Distance Matrix) |
| :--- | :--- | :--- |
| **Definition** | Shortest geometric arc across the Earth's surface between Store `(lat, lng)` and Customer `(lat, lng)` ("as the crow flies"). | Actual legal turn-by-turn vehicle travel distance along streets, one-way grids, ramps, and intersections. |
| **Behavior on South Side Chicago** | Treats East/West/Diagonal roads equally. Cannot see physical barriers near `7116 S Yates Blvd` such as **Jackson Park**, **railroad viaducts / Metra Electric & freight corridors**, **Rainbow Beach / Lake Michigan shoreline**, or **one-way streets / I-90 Skyway splits**. | Routes drivers legally around parks, lakefront boundaries, divided highways, and diagonal avenues (e.g., *S Stony Island Ave*, *S South Chicago Ave*, *E 71st St*). |
| **Typical Ratio vs. Haversine** | Baseline (`1.0x` radius = `3.00 mi`) | Typically **`1.20x` to `1.45x` longer** in urban grids (a point `2.6 mi` straight-line across Jackson Park or rail lines can be `3.4–3.8 road miles` for a driver). |
| **Latency & Cost** | `< 1 ms`, **$0.00**, offline-capable. | `200–350 ms` network hop; requires external API (`$5–$10 / 1,000 calls` on Google Routes or Mapbox Matrix). |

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
