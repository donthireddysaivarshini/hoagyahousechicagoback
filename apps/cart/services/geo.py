import math
import re
from typing import Dict, Any, Optional, Tuple
import requests
from django.conf import settings
from django.core.cache import cache

# Hoagy House Chicago Flagship Anchor: 7116 S Yates Blvd, Chicago, IL 60649
STORE_LATITUDE = 41.765630
STORE_LONGITUDE = -87.566270
STORE_ADDRESS_QUERY = "7116 S Yates Blvd, Chicago, IL 60649"
MAX_DELIVERY_RADIUS_MILES = getattr(settings, "LOCAL_DELIVERY_RADIUS_MILES", 3.0)

# Approximate centroid coordinates for primary South Side Chicago ZIP codes within radius
CHICAGO_ZIP_CENTROIDS = {
    "60649": (41.7628, -87.5684),  # South Shore (Core - ~0.5 mi)
    "60637": (41.7806, -87.6015),  # Woodlawn / South Hyde Park (~2.0 mi)
    "60617": (41.7331, -87.5558),  # South Chicago (~2.3 mi)
    "60619": (41.7439, -87.6163),  # Grand Crossing / Park Manor (~2.8 mi)
    "60615": (41.8016, -87.5973),  # Hyde Park South (~2.8 mi)
}

METERS_PER_MILE = 1609.344
USER_AGENT = "HoagyHouseChicago/1.0 (https://hoagyhousechicago.com)"


class GeoDistanceEngine:
    """
    Hybrid geocoding & road-distance engine enforcing Hoagy House Chicago's strict
    3.0-mile delivery boundary from 7116 S Yates Blvd, Chicago, IL 60649.

    Provider priority (cached for 24h per normalized address):
      1. Explicit customer coordinates (lat/lng) when provided
      2. Google Maps Distance Matrix API (if GOOGLE_MAPS_API_KEY is configured)
      3. Geoapify Geocoding + Routing API (if GEOAPIFY_API_KEY is configured)
      4. Zero-key free stack: U.S. Census Geocoder / OpenStreetMap Nominatim + OSRM driving route
      5. Strict 5-digit South Side Chicago ZIP fallback when offline/disabled
    """

    STORE_LATITUDE = STORE_LATITUDE
    STORE_LONGITUDE = STORE_LONGITUDE
    MAX_DELIVERY_RADIUS_MILES = MAX_DELIVERY_RADIUS_MILES
    STORE_LAT = STORE_LATITUDE
    STORE_LNG = STORE_LONGITUDE

    @staticmethod
    def haversine_distance_miles(
        lat1: float,
        lon1: float,
        lat2: float = STORE_LATITUDE,
        lon2: float = STORE_LONGITUDE,
    ) -> float:
        R = 3958.8
        phi1 = math.radians(lat1)
        phi2 = math.radians(lat2)
        delta_phi = math.radians(lat2 - lat1)
        delta_lambda = math.radians(lon2 - lon1)
        a = (
            math.sin(delta_phi / 2.0) ** 2
            + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
        )
        c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
        return round(R * c, 2)

    @staticmethod
    def _build_address_query(address_data: dict) -> Tuple[str, str, str]:
        street = str(address_data.get("street") or address_data.get("street_address") or "").strip()
        raw_zip = str(
            address_data.get("zipCode")
            or address_data.get("postal_code")
            or address_data.get("zip")
            or ""
        ).strip()
        city = str(address_data.get("city") or "").strip()
        state = str(address_data.get("state") or "").strip()

        parts = [p for p in [street] if p]
        # Only qualify with Chicago, IL when ZIP is a Chicago 606xx ZIP or city explicitly says Chicago
        is_chicago_zip = raw_zip.isdigit() and raw_zip.startswith("606")
        if is_chicago_zip and "chicago" not in street.lower():
            if city:
                parts.append(city)
            else:
                parts.append("Chicago")
            parts.append(state or "IL")
        elif city and city.lower() != "chicago" and city.lower() not in street.lower():
            parts.append(city)
            if state:
                parts.append(state)
        elif not raw_zip and not is_chicago_zip and city:
            parts.append(city)
            if state:
                parts.append(state)

        if raw_zip:
            parts.append(raw_zip)

        return ", ".join(parts), street, raw_zip

    @classmethod
    def _google_distance_matrix(cls, query: str) -> Optional[Dict[str, Any]]:
        api_key = getattr(settings, "GOOGLE_MAPS_API_KEY", "")
        if not api_key or not query:
            return None
        try:
            resp = requests.get(
                "https://maps.googleapis.com/maps/api/distancematrix/json",
                params={
                    "origins": f"{STORE_LATITUDE},{STORE_LONGITUDE}",
                    "destinations": query,
                    "mode": "driving",
                    "units": "imperial",
                    "key": api_key,
                },
                timeout=6,
            )
            if resp.status_code != 200:
                return None
            data = resp.json()
            element = data.get("rows", [{}])[0].get("elements", [{}])[0]
            if element.get("status") != "OK":
                return None
            meters = element["distance"]["value"]
            miles = round(meters / METERS_PER_MILE, 2)
            dest = (data.get("destination_addresses") or [""])[0]
            return {"distance_miles": miles, "method": "google_distance_matrix", "matched_address": dest}
        except (requests.RequestException, ValueError, KeyError, IndexError):
            return None

    @classmethod
    def _geocode_us_census(cls, query: str) -> Optional[Tuple[float, float, str]]:
        try:
            resp = requests.get(
                "https://geocoding.geo.census.gov/geocoder/locations/onelineaddress",
                params={"address": query, "benchmark": "Public_AR_Current", "format": "json"},
                timeout=6,
            )
            if resp.status_code != 200:
                return None
            matches = resp.json().get("result", {}).get("addressMatches", [])
            if not matches:
                return None
            coords = matches[0]["coordinates"]
            return float(coords["y"]), float(coords["x"]), matches[0].get("matchedAddress", "")
        except (requests.RequestException, ValueError, KeyError, IndexError):
            return None

    @classmethod
    def _geocode_nominatim(cls, query: str) -> Optional[Tuple[float, float, str]]:
        try:
            resp = requests.get(
                "https://nominatim.openstreetmap.org/search",
                params={"q": query, "format": "json", "limit": 1},
                headers={"User-Agent": USER_AGENT},
                timeout=6,
            )
            if resp.status_code != 200:
                return None
            rows = resp.json()
            if not rows:
                return None
            return float(rows[0]["lat"]), float(rows[0]["lon"]), rows[0].get("display_name", "")
        except (requests.RequestException, ValueError, KeyError, IndexError):
            return None

    @classmethod
    def _geocode_geoapify(cls, query: str) -> Optional[Tuple[float, float, str]]:
        api_key = getattr(settings, "GEOAPIFY_API_KEY", "")
        if not api_key or not query:
            return None
        try:
            resp = requests.get(
                "https://api.geoapify.com/v1/geocode/search",
                params={"text": query, "limit": 1, "apiKey": api_key},
                timeout=6,
            )
            if resp.status_code != 200:
                return None
            features = resp.json().get("features", [])
            if not features:
                return None
            props = features[0].get("properties", {})
            return float(props["lat"]), float(props["lon"]), props.get("formatted", "")
        except (requests.RequestException, ValueError, KeyError, IndexError):
            return None

    @classmethod
    def _osrm_driving_miles(cls, lat: float, lon: float) -> Optional[float]:
        try:
            url = (
                f"https://router.project-osrm.org/route/v1/driving/"
                f"{STORE_LONGITUDE},{STORE_LATITUDE};{lon},{lat}?overview=false"
            )
            resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=6)
            if resp.status_code != 200:
                return None
            routes = resp.json().get("routes", [])
            if not routes:
                return None
            meters = float(routes[0]["distance"])
            return round(meters / METERS_PER_MILE, 2)
        except (requests.RequestException, ValueError, KeyError, IndexError):
            return None

    @classmethod
    def resolve_coordinates(cls, address_data: dict) -> Tuple[Optional[float], Optional[float]]:
        """
        Extracts or estimates latitude and longitude from delivery address dictionary.
        """
        lat = address_data.get("latitude") or address_data.get("lat")
        lon = address_data.get("longitude") or address_data.get("lng") or address_data.get("lon")
        if lat is not None and lon is not None:
            try:
                return float(lat), float(lon)
            except (ValueError, TypeError):
                pass

        raw_zip = str(
            address_data.get("zipCode")
            or address_data.get("postal_code")
            or address_data.get("zip")
            or ""
        ).strip()
        if raw_zip.isdigit() and len(raw_zip) == 5 and raw_zip in CHICAGO_ZIP_CENTROIDS:
            return CHICAGO_ZIP_CENTROIDS[raw_zip]

        return None, None

    @classmethod
    def _get_max_radius_miles(cls, override_miles: Optional[float] = None) -> float:
        if override_miles is not None:
            return float(override_miles)
        try:
            from content.models import SiteSettings
            return float(SiteSettings.get_pricing_config()["delivery_radius_miles"])
        except Exception:
            return float(getattr(settings, "LOCAL_DELIVERY_RADIUS_MILES", MAX_DELIVERY_RADIUS_MILES))

    @classmethod
    def evaluate_delivery_address(
        cls, address_data: Optional[dict], max_miles: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Full multi-tier delivery radius evaluation returning eligibility, distance in miles,
        method used, matched formatted address, and user-facing feedback.
        """
        address_data = address_data if isinstance(address_data, dict) else {}
        max_miles = cls._get_max_radius_miles(max_miles)
        live_enabled = bool(getattr(settings, "ENABLE_LIVE_GEOCODING", False))

        # 1. Explicit GPS coordinates passed by client
        explicit_lat = address_data.get("latitude") or address_data.get("lat")
        explicit_lon = address_data.get("longitude") or address_data.get("lng") or address_data.get("lon")
        if explicit_lat is not None and explicit_lon is not None:
            try:
                lat_f, lon_f = float(explicit_lat), float(explicit_lon)
                straight_miles = cls.haversine_distance_miles(lat_f, lon_f)
                if live_enabled and straight_miles <= max_miles + 1.0:
                    driving_miles = cls._osrm_driving_miles(lat_f, lon_f)
                    if driving_miles is not None:
                        return cls._format_result(
                            driving_miles, max_miles, "gps_osrm_driving", "", lat_f, lon_f
                        )
                return cls._format_result(
                    straight_miles, max_miles, "gps_haversine", "", lat_f, lon_f
                )
            except (ValueError, TypeError):
                pass

        query, street, raw_zip = cls._build_address_query(address_data)
        if not raw_zip or not street:
            return {
                "eligible": False,
                "distance_miles": 99.9,
                "latitude": None,
                "longitude": None,
                "method": "validation",
                "matched_address": "",
                "message": "Please enter a full Chicago street address (with house number) and 5-digit ZIP code within 3.0 miles of 7116 S Yates Blvd.",
            }

        # Check 24h cache first for fast repeated checkout typing
        cache_key = f"hoagy_geo_v3:{re.sub(r'[^a-z0-9]', '', query.lower())[:120]}"
        if live_enabled and query:
            cached = cache.get(cache_key)
            if isinstance(cached, dict):
                return cached

            # Tier A: Google Maps Distance Matrix (if configured)
            g_res = cls._google_distance_matrix(query)
            if g_res:
                result = cls._format_result(
                    g_res["distance_miles"], max_miles, g_res["method"], g_res["matched_address"]
                )
                cache.set(cache_key, result, 86400)
                return result

            # Tier B: Live Geocoder (Geoapify -> US Census for US ZIPs -> Nominatim global)
            geo_match = cls._geocode_geoapify(query)
            geocode_source = "geoapify"
            if not geo_match and raw_zip.isdigit() and len(raw_zip) == 5 and street:
                geo_match = cls._geocode_us_census(query)
                geocode_source = "us_census"
            if not geo_match:
                geo_match = cls._geocode_nominatim(query)
                geocode_source = "nominatim"

            if geo_match:
                g_lat, g_lon, matched_addr = geo_match
                straight_miles = cls.haversine_distance_miles(g_lat, g_lon)
                if straight_miles > max_miles + 1.0:
                    result = cls._format_result(
                        straight_miles, max_miles, f"{geocode_source}_haversine", matched_addr, g_lat, g_lon
                    )
                    cache.set(cache_key, result, 86400)
                    return result

                # Near boundary (<= 4.0 mi straight line): verify real road driving miles via OSRM
                driving_miles = cls._osrm_driving_miles(g_lat, g_lon)
                if driving_miles is not None:
                    result = cls._format_result(
                        driving_miles, max_miles, f"{geocode_source}_osrm_driving", matched_addr, g_lat, g_lon
                    )
                    cache.set(cache_key, result, 86400)
                    return result

                est_driving = round(straight_miles * 1.2, 2)
                result = cls._format_result(
                    est_driving, max_miles, f"{geocode_source}_estimated_road", matched_addr, g_lat, g_lon
                )
                cache.set(cache_key, result, 86400)
                return result

            # When live geocoding is enabled and could not resolve exact street coordinates,
            # do not blindly trust wide ZIP centroids (a single ZIP can span > 3 miles).
            return {
                "eligible": False,
                "distance_miles": 99.9,
                "latitude": None,
                "longitude": None,
                "method": "unverified_street",
                "matched_address": "",
                "message": "Could not verify exact street coordinates for that address. Please enter a complete Chicago street address (e.g. 7300 S Shore Dr, 60649) or use your GPS location.",
            }

        # Tier C: Offline / Unit Test ZIP centroid fallback (only when live geocoding is disabled)
        if raw_zip.isdigit() and len(raw_zip) == 5 and raw_zip in CHICAGO_ZIP_CENTROIDS:
            z_lat, z_lon = CHICAGO_ZIP_CENTROIDS[raw_zip]
            dist = cls.haversine_distance_miles(z_lat, z_lon)
            return cls._format_result(dist, max_miles, "zip_centroid", f"Chicago, IL {raw_zip}", z_lat, z_lon)

        return {
            "eligible": False,
            "distance_miles": 99.9,
            "latitude": None,
            "longitude": None,
            "method": "zip_out_of_zone",
            "matched_address": "",
            "message": f"We currently deliver only within {max_miles} miles of 7116 S Yates Blvd, Chicago, IL 60649. Postal/ZIP '{raw_zip}' is outside our delivery zone.",
        }

    @staticmethod
    def _format_result(
        distance_miles: float,
        max_miles: float,
        method: str,
        matched_address: str,
        latitude: Optional[float] = None,
        longitude: Optional[float] = None,
    ) -> Dict[str, Any]:
        lat_val = round(latitude, 6) if latitude is not None else None
        lon_val = round(longitude, 6) if longitude is not None else None
        if distance_miles > max_miles:
            addr_hint = f" ({matched_address})" if matched_address else ""
            return {
                "eligible": False,
                "distance_miles": distance_miles,
                "latitude": lat_val,
                "longitude": lon_val,
                "method": method,
                "matched_address": matched_address,
                "message": (
                    f"The delivery address{addr_hint} is {distance_miles} miles away. "
                    f"Hoagy House delivery is strictly limited to {max_miles} miles from 7116 S Yates Blvd, Chicago, IL 60649. "
                    f"Please select Store Pickup or enter an address within our South Side delivery zone."
                ),
            }
        return {
            "eligible": True,
            "distance_miles": distance_miles,
            "latitude": lat_val,
            "longitude": lon_val,
            "method": method,
            "matched_address": matched_address,
            "message": f"Address is {distance_miles} miles away (within {max_miles} mi delivery zone).",
        }

    @classmethod
    def reverse_geocode_coordinates(cls, lat: float, lon: float) -> Dict[str, Any]:
        """
        Reverse-geocodes pinned (lat, lon) coordinates using OpenStreetMap Nominatim (or cached result)
        and evaluates driving distance eligibility from Hoagy House Chicago.
        """
        eval_res = cls.evaluate_delivery_address({"latitude": lat, "longitude": lon})
        cache_key = f"hoagy_revgeo_v1:{round(lat, 5)}:{round(lon, 5)}"
        rev = cache.get(cache_key)
        if not isinstance(rev, dict):
            rev = {"street": "", "city": "", "state": "", "zipCode": "", "matchedAddress": ""}
            if bool(getattr(settings, "ENABLE_LIVE_GEOCODING", False)):
                try:
                    resp = requests.get(
                        "https://nominatim.openstreetmap.org/reverse",
                        params={"lat": lat, "lon": lon, "format": "jsonv2", "addressdetails": 1},
                        headers={"User-Agent": USER_AGENT},
                        timeout=6,
                    )
                    if resp.status_code == 200:
                        data = resp.json()
                        addr = data.get("address") or {}
                        house = str(addr.get("house_number") or "").strip()
                        road = str(addr.get("road") or addr.get("pedestrian") or addr.get("footway") or "").strip()
                        locality = str(
                            addr.get("neighbourhood")
                            or addr.get("suburb")
                            or addr.get("quarter")
                            or addr.get("amenity")
                            or addr.get("building")
                            or ""
                        ).strip()
                        display = str(data.get("display_name") or "").strip()
                        short_display = ", ".join(p.strip() for p in display.split(",")[:2] if p.strip())
                        street = (
                            f"{house} {road}".strip()
                            or locality
                            or str(data.get("name") or "").strip()
                            or short_display
                            or f"Pinned ({lat:.5f}, {lon:.5f})"
                        )
                        city = str(
                            addr.get("city") or addr.get("town") or addr.get("village") or addr.get("suburb") or ""
                        ).strip()
                        state = str(addr.get("state") or "").strip()
                        zip_code = str(addr.get("postcode") or "").split("-")[0].strip()
                        matched = display or street
                        rev = {
                            "street": street,
                            "city": city,
                            "state": state,
                            "zipCode": zip_code,
                            "matchedAddress": matched,
                        }
                        cache.set(cache_key, rev, 86400)
                except (requests.RequestException, ValueError):
                    pass

        return {
            **eval_res,
            "street": rev.get("street", ""),
            "city": rev.get("city", ""),
            "state": rev.get("state", ""),
            "zipCode": rev.get("zipCode", ""),
            "matched_address": rev.get("matchedAddress") or eval_res.get("matched_address", ""),
        }

    @classmethod
    def validate_delivery_radius(cls, address_data: dict) -> Tuple[bool, float, str]:
        """
        Backward-compatible wrapper returning (is_valid, distance_miles, message).
        """
        res = cls.evaluate_delivery_address(address_data)
        return res["eligible"], res["distance_miles"], res["message"]
