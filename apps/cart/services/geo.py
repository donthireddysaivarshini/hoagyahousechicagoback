import math
from typing import Tuple, Optional
from django.conf import settings

# Hoagy House Chicago Flagship Anchor: 7116 S Yates Blvd, Chicago, IL 60649
STORE_LATITUDE = 41.765630
STORE_LONGITUDE = -87.566270
MAX_DELIVERY_RADIUS_MILES = getattr(settings, "LOCAL_DELIVERY_RADIUS_MILES", 3.0)

# Approximate centroid coordinates for primary South Side Chicago ZIP codes within radius
CHICAGO_ZIP_CENTROIDS = {
    "60649": (41.7628, -87.5684),  # South Shore (Core - ~0.5 mi)
    "60637": (41.7806, -87.6015),  # Woodlawn / South Hyde Park (~2.0 mi)
    "60617": (41.7331, -87.5558),  # South Chicago (~2.3 mi)
    "60619": (41.7439, -87.6163),  # Grand Crossing / Park Manor (~2.8 mi)
    "60615": (41.8016, -87.5973),  # Hyde Park South (~2.8 mi)
}


class GeoDistanceEngine:
    """
    Computes geodesic distance between customer delivery address and
    Hoagy House Chicago (7116 S Yates Blvd), enforcing the strict 3.0-mile delivery boundary.
    """
    STORE_LATITUDE = STORE_LATITUDE
    STORE_LONGITUDE = STORE_LONGITUDE
    MAX_DELIVERY_RADIUS_MILES = MAX_DELIVERY_RADIUS_MILES
    MAX_DELIVERY_RADIUS_MILES = MAX_DELIVERY_RADIUS_MILES
    STORE_LAT = STORE_LATITUDE
    STORE_LNG = STORE_LONGITUDE

    @staticmethod
    def haversine_distance_miles(lat1: float, lon1: float, lat2: float = STORE_LATITUDE, lon2: float = STORE_LONGITUDE) -> float:
        """
        Calculates the great-circle distance between two points on Earth in miles
        using the Haversine formula.
        """
        # Earth radius in miles
        R = 3958.8

        phi1 = math.radians(lat1)
        phi2 = math.radians(lat2)
        delta_phi = math.radians(lat2 - lat1)
        delta_lambda = math.radians(lon2 - lon1)

        a = math.sin(delta_phi / 2.0) ** 2 + \
            math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
        c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))

        distance = R * c
        return round(distance, 2)

    @classmethod
    def resolve_coordinates(cls, address_data: dict) -> Tuple[Optional[float], Optional[float]]:
        """
        Extracts or estimates latitude and longitude from delivery address dictionary.
        Supports explicit latitude/longitude, or falls back to known Chicago zip centroids.
        """
        lat = address_data.get("latitude") or address_data.get("lat")
        lon = address_data.get("longitude") or address_data.get("lng") or address_data.get("lon")

        if lat is not None and lon is not None:
            try:
                return float(lat), float(lon)
            except (ValueError, TypeError):
                pass

        # Fallback to ZIP code centroid if available (strictly 5-digit US ZIP)
        raw_zip = str(address_data.get("zipCode") or address_data.get("postal_code") or address_data.get("zip") or "").strip()
        if raw_zip.isdigit() and len(raw_zip) == 5 and raw_zip in CHICAGO_ZIP_CENTROIDS:
            return CHICAGO_ZIP_CENTROIDS[raw_zip]

        return None, None

    @classmethod
    def validate_delivery_radius(cls, address_data: dict) -> Tuple[bool, float, str]:
        """
        Validates if the provided address is within the 3.0-mile delivery boundary.
        Returns: (is_valid, distance_miles, message)
        """
        lat, lon = cls.resolve_coordinates(address_data)

        if lat is None or lon is None:
            raw_zip = str(address_data.get("zipCode") or address_data.get("postal_code") or address_data.get("zip") or "").strip()
            if not raw_zip:
                return False, 99.9, "Please enter a 5-digit Chicago delivery ZIP code within 3.0 miles of 7116 S Yates Blvd (e.g. 60649, 60637, 60617, 60619, 60615)."
            return False, 99.9, f"We currently deliver only within 3.0 miles of 7116 S Yates Blvd, Chicago, IL 60649. Postal/ZIP '{raw_zip}' is outside our delivery zone."

        distance = cls.haversine_distance_miles(lat, lon)

        if distance > MAX_DELIVERY_RADIUS_MILES:
            msg = (
                f"The delivery address is {distance} miles away. "
                f"Hoagy House delivery is strictly limited to {MAX_DELIVERY_RADIUS_MILES} miles from 7116 S Yates Blvd. "
                f"Please select In-Store Pickup or enter an address within our delivery zone."
            )
            return False, distance, msg

        return True, distance, f"Address is {distance} miles away (within {MAX_DELIVERY_RADIUS_MILES} mi delivery zone)."
