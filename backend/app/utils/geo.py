"""Kerala districts, approximate coordinates, and Haversine distance utility."""
import math
from typing import Optional

KERALA_DISTRICTS: dict[str, tuple[float, float]] = {
    "Thiruvananthapuram": (8.5241, 76.9366),
    "Kollam": (8.8932, 76.6141),
    "Pathanamthitta": (9.2648, 76.7870),
    "Alappuzha": (9.4981, 76.3388),
    "Kottayam": (9.5916, 76.5222),
    "Idukki": (9.8494, 76.9717),
    "Ernakulam": (9.9816, 76.2999),
    "Thrissur": (10.5276, 76.2144),
    "Palakkad": (10.7867, 76.6548),
    "Malappuram": (11.0510, 76.0711),
    "Kozhikode": (11.2588, 75.7804),
    "Wayanad": (11.6854, 76.1320),
    "Kannur": (11.8745, 75.3704),
    "Kasaragod": (12.4996, 74.9869),
}

EARTH_RADIUS_KM = 6371.0


def haversine_km(
    lat1: Optional[float],
    lon1: Optional[float],
    lat2: Optional[float],
    lon2: Optional[float],
) -> Optional[float]:
    """Calculate great-circle distance in kilometers between two lat/lon points."""
    if None in (lat1, lon1, lat2, lon2):
        return None
    lat1_f, lon1_f = math.radians(float(lat1)), math.radians(float(lon1))
    lat2_f, lon2_f = math.radians(float(lat2)), math.radians(float(lon2))
    dlat = lat2_f - lat1_f
    dlon = lon2_f - lon1_f
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1_f) * math.cos(lat2_f) * math.sin(dlon / 2) ** 2
    )
    c = 2 * math.asin(min(1.0, math.sqrt(a)))
    return round(EARTH_RADIUS_KM * c, 2)


def coords_for_district(district: Optional[str]) -> tuple[Optional[float], Optional[float]]:
    """Return approximate (lat, lon) for a Kerala district name, if known."""
    if not district:
        return None, None
    key = district.strip()
    if key in KERALA_DISTRICTS:
        return KERALA_DISTRICTS[key]
    for name, coords in KERALA_DISTRICTS.items():
        if name.lower() in key.lower():
            return coords
    return None, None
