import json
from datetime import date

import httpx

from app.modules.routing.estimator import OtpEstimator

DEAK = (47.4979, 19.0544)
OKTOGON = (47.5052, 19.0632)


def _otp(handler, **kw) -> OtpEstimator:
    return OtpEstimator(
        "http://otp.test/otp/gtfs/v1",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
        **kw,
    )


def test_parses_fastest_itinerary_and_caches():
    calls = []

    def handler(req):
        calls.append(json.loads(req.content))
        return httpx.Response(
            200,
            json={
                "data": {
                    "plan": {
                        "itineraries": [
                            {
                                "duration": 900,
                                "legs": [{"mode": "WALK"}, {"mode": "SUBWAY"}, {"mode": "WALK"}],
                            },
                            {"duration": 1250, "legs": [{"mode": "WALK"}]},
                        ]
                    }
                }
            },
        )

    otp = _otp(handler)
    e = otp.estimate(*DEAK, *OKTOGON)
    assert (e.minutes, e.mode, e.provider) == (15, "transit", "otp")
    assert e.distance_km > 0.5
    # a point ~20 m away hits the cache
    otp.estimate(DEAK[0] + 0.0001, DEAK[1], *OKTOGON)
    assert len(calls) == 1
    v = calls[0]["variables"]
    assert v["time"] == "17:00" and date.fromisoformat(v["date"]).weekday() == 1


def test_falls_back_and_backs_off_when_otp_is_down():
    calls = []

    def handler(req):
        calls.append(1)
        return httpx.Response(503)

    otp = _otp(handler, cooldown=60)
    a = otp.estimate(*DEAK, *OKTOGON)
    b = otp.estimate(*OKTOGON, *DEAK)
    assert a.provider == b.provider == "heuristic"
    assert len(calls) == 1  # second call skipped during cooldown


def test_no_itinerary_uses_heuristic_without_cooldown():
    calls = []

    def handler(req):
        calls.append(1)
        return httpx.Response(200, json={"data": {"plan": {"itineraries": []}}})

    otp = _otp(handler)
    assert otp.estimate(*DEAK, *OKTOGON).provider == "heuristic"
    otp.estimate(*OKTOGON, *DEAK)
    assert len(calls) == 2


def test_graphql_errors_are_failures():
    otp = _otp(lambda req: httpx.Response(200, json={"errors": [{"message": "boom"}]}))
    assert otp.estimate(*DEAK, *OKTOGON).provider == "heuristic"
    assert otp.down_until > 0
