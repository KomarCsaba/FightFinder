from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.modules.routing.estimator import TravelTimeEstimator, get_estimator

router = APIRouter(prefix="/routing", tags=["routing"])


class Point(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)


class EstimateRequest(BaseModel):
    # The origin (often a home address) is used for this calculation only and never stored.
    origin: Point
    destination: Point


class EstimateResponse(BaseModel):
    minutes: int
    distance_km: float
    mode: str
    provider: str


@router.post("/estimate", response_model=EstimateResponse)
def estimate(req: EstimateRequest, estimator: TravelTimeEstimator = Depends(get_estimator)):
    e = estimator.estimate(req.origin.lat, req.origin.lng, req.destination.lat, req.destination.lng)
    return EstimateResponse(**e.__dict__)
