from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

import app.database.models  # noqa: F401  (register all models)
from app.core.config import get_settings
from app.modules.admin.router import router as admin
from app.modules.auth.router import router as account
from app.modules.geography.router import router as geography
from app.modules.gyms.router import router as gyms
from app.modules.notifications.router import router as notifications
from app.modules.optimizer.router import router as planner
from app.modules.owner.router import router as owner
from app.modules.planner.router import router as personal_plans
from app.modules.pricing.router import router as pricing
from app.modules.quality.router import router as quality
from app.modules.routing.router import router as routing
from app.modules.schedules.router import router as schedules
from app.modules.seo.router import router as seo
from app.modules.sports.router import router as sports


def create_app() -> FastAPI:
    app = FastAPI(
        title="FightFinder API",
        version="0.1.0",
        description="Budapest combat sports schedule – search, planning and data quality.",
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=get_settings().cors_origins,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
        allow_headers=["*"],
    )
    v1 = APIRouter(prefix="/api/v1")
    for r in (
        sports,
        geography,
        gyms,
        schedules,
        routing,
        pricing,
        planner,
        quality,
        account,
        personal_plans,
        notifications,
        owner,
        admin,
        seo,
    ):
        v1.include_router(r)
    app.include_router(v1)

    @app.get("/healthz", tags=["ops"])
    def health():
        return {"status": "ok"}

    return app


app = create_app()
