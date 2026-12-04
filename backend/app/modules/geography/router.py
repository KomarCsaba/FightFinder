from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.schemas import ApiModel
from app.database.session import get_db
from app.modules.geography.models import District

router = APIRouter(prefix="/districts", tags=["geography"])


class DistrictOut(ApiModel):
    slug: str
    number: int | None
    name_hu: str
    name_en: str


@router.get("", response_model=list[DistrictOut])
def list_districts(db: Session = Depends(get_db)):
    return db.scalars(select(District).order_by(District.number, District.name_hu)).all()
