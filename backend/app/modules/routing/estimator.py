"""Travel time estimation.

The production implementation queries OpenTripPlanner (BKK GTFS + OSM) and caches
results in Redis. Until OTP is deployed — and as the fallback whenever it is down —
we use a conservative straight-line heuristic calibrated for Budapest public transport.
Every response says which estimator produced it, so the UI can label estimates.
"""

import logging
import math
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass
from datetime import date, timedelta
from functools import lru_cache
from typing import Protocol

import httpx

from app.core.config import get_settings

log = logging.getLogger("fightfinder.routing")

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


PLAN_QUERY = """
query Plan($from: InputCoordinates!, $to: InputCoordinates!, $date: String!, $time: String!) {
  plan(from: $from, to: $to, date: $date, time: $time, numItineraries: 3,
       transportModes: [{mode: WALK}, {mode: TRANSIT}]) {
    itineraries { duration legs { mode } }
  }
}
"""


class OtpEstimator:
    """OpenTripPlanner 2 (GTFS GraphQL API) with BKK GTFS + OSM.

    Times are for a typical training departure (next Tuesday 17:00), so results are
    stable and cacheable. Coordinates are rounded to ~100 m for the cache key; the
    origin is never logged or persisted. On any failure the heuristic answers and OTP
    is skipped for `cooldown` seconds, so a down OTP never slows search down.
    """

    def __init__(
        self,
        url: str,
        client: httpx.Client | None = None,
        timeout: float = 2.5,
        cache_size: int = 20_000,
        cache_ttl: float = 7 * 86400,
        cooldown: float = 60.0,
    ):
        self.url = url
        self.client = client or httpx.Client(timeout=timeout)
        self.fallback = HeuristicEstimator()
        self.cache: OrderedDict[tuple, tuple[float, TravelEstimate]] = OrderedDict()
        self.cache_size, self.cache_ttl, self.cooldown = cache_size, cache_ttl, cooldown
        self.down_until = 0.0
        self.lock = threading.Lock()

    @staticmethod
    def departure(today: date | None = None) -> tuple[str, str]:
        d = (today or date.today()) + timedelta(days=1)
        while d.weekday() != 1:
            d += timedelta(days=1)
        return d.isoformat(), "17:00"

    def _query(self, lat1: float, lon1: float, lat2: float, lon2: float) -> TravelEstimate | None:
        day, at = self.departure()
        r = self.client.post(
            self.url,
            json={
                "query": PLAN_QUERY,
                "variables": {
                    "from": {"lat": lat1, "lon": lon1},
                    "to": {"lat": lat2, "lon": lon2},
                    "date": day,
                    "time": at,
                },
            },
        )
        r.raise_for_status()
        body = r.json()
        if body.get("errors"):
            raise RuntimeError(str(body["errors"])[:200])
        its = (body.get("data") or {}).get("plan", {}).get("itineraries") or []
        if not its:
            return None  # e.g. outside the GTFS area: let the heuristic answer
        best = min(its, key=lambda i: i["duration"])
        walk_only = all(leg["mode"] == "WALK" for leg in best["legs"])
        return TravelEstimate(
            minutes=max(1, math.ceil(best["duration"] / 60)),
            distance_km=round(haversine_km(lat1, lon1, lat2, lon2), 2),
            mode="walk" if walk_only else "transit",
            provider="otp",
        )

    def estimate(self, lat1: float, lon1: float, lat2: float, lon2: float) -> TravelEstimate:
        key = (round(lat1, 3), round(lon1, 3), round(lat2, 3), round(lon2, 3))
        now = time.monotonic()
        with self.lock:
            hit = self.cache.get(key)
            if hit and now - hit[0] < self.cache_ttl:
                self.cache.move_to_end(key)
                return hit[1]
            if now < self.down_until:
                return self.fallback.estimate(lat1, lon1, lat2, lon2)
        try:
            result = self._query(*key)
        except Exception as e:  # noqa: BLE001
            log.warning(
                "OTP unavailable (%s), using heuristic for %ss", type(e).__name__, self.cooldown
            )
            with self.lock:
                self.down_until = time.monotonic() + self.cooldown
            return self.fallback.estimate(lat1, lon1, lat2, lon2)
        if result is None:
            return self.fallback.estimate(lat1, lon1, lat2, lon2)
        with self.lock:
            self.cache[key] = (now, result)
            if len(self.cache) > self.cache_size:
                self.cache.popitem(last=False)
        return result


@lru_cache
def _otp(url: str) -> OtpEstimator:
    return OtpEstimator(url)


def get_estimator() -> TravelTimeEstimator:
    url = get_settings().otp_url
    return _otp(url) if url else HeuristicEstimator()
