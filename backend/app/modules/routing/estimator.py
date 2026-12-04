"""Travel time estimation.

The production implementation queries OpenTripPlanner (BKK GTFS + OSM) and caches
results in Redis. Until OTP is deployed — and as the fallback whenever it is down —
we use a conservative straight-line heuristic calibrated for Budapest public transport.
Every response says which estimator produced it, so the UI can label estimates.
"""

import math
from dataclasses import dataclass
from typing import Protocol

EARTH_RADIUS_KM = 6371.0088


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


@dataclass(frozen=True)
class TravelEstimate:
    minutes: int
    distance_km: float
    mode: str  # "walk" | "transit"
    provider: str  # "heuristic" | "otp"


class TravelTimeEstimator(Protocol):
    def estimate(self, lat1: float, lon1: float, lat2: float, lon2: float) -> TravelEstimate: ...


class HeuristicEstimator:
    """Walk if under ~1.2 km, otherwise transit: fixed overhead (walk to stop + average
    wait) plus network distance (straight line × detour factor) at average transit speed."""

    WALK_KMH = 4.8
    WALK_THRESHOLD_KM = 1.2
    DETOUR = 1.35
    TRANSIT_KMH = 19.0
    TRANSIT_OVERHEAD_MIN = 9

    def estimate(self, lat1: float, lon1: float, lat2: float, lon2: float) -> TravelEstimate:
        km = haversine_km(lat1, lon1, lat2, lon2)
        walk_min = km * self.DETOUR / self.WALK_KMH * 60
        if km <= self.WALK_THRESHOLD_KM:
            return TravelEstimate(max(1, math.ceil(walk_min)), round(km, 2), "walk", "heuristic")
        transit = self.TRANSIT_OVERHEAD_MIN + km * self.DETOUR / self.TRANSIT_KMH * 60
        if walk_min < transit:
            return TravelEstimate(math.ceil(walk_min), round(km, 2), "walk", "heuristic")
        return TravelEstimate(math.ceil(transit), round(km, 2), "transit", "heuristic")


def get_estimator() -> TravelTimeEstimator:
    return HeuristicEstimator()
