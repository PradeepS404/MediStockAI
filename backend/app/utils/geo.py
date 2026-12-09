import math
from typing import Tuple


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate great-circle distance in kilometers between two coordinates."""
    r = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return round(r * c, 1)


def estimate_transport_days(
    lat1: float, lon1: float, lat2: float, lon2: float
) -> Tuple[float, float]:
    """Return (distance_km, estimated_transport_days) between two facilities."""
    dist_km = haversine_km(lat1, lon1, lat2, lon2)
    if dist_km <= 40:
        days = 0.5
    elif dist_km <= 100:
        days = 1.0
    elif dist_km <= 200:
        days = 1.5
    else:
        days = round(max(2.0, dist_km / 120.0), 1)
    return dist_km, days

