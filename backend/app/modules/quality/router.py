from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field, model_validator
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.modules.gyms.models import Gym
from app.modules.quality.models import DataReport
from app.modules.schedules.models import ClassTemplate

router = APIRouter(prefix="/reports", tags=["data-quality"])


class ReportIn(BaseModel):
    gym_id: int | None = None
    class_template_id: int | None = None
    category: Literal["wrong_time", "cancelled", "closed", "wrong_price", "other"]
    message: str = Field(min_length=5, max_length=2000)
    contact_email: EmailStr | None = None

    @model_validator(mode="after")
    def _target(self):
        if self.gym_id is None and self.class_template_id is None:
            raise ValueError("gym_id or class_template_id is required")
        return self


class ReportOut(BaseModel):
    id: int
    status: str


@router.post("", response_model=ReportOut, status_code=201)
def create_report(body: ReportIn, db: Session = Depends(get_db)):
    if body.gym_id is not None and not db.get(Gym, body.gym_id):
        raise HTTPException(404, "Gym not found")
    if body.class_template_id is not None and not db.get(ClassTemplate, body.class_template_id):
        raise HTTPException(404, "Class not found")
    report = DataReport(**body.model_dump())
    db.add(report)
    db.commit()
    return ReportOut(id=report.id, status=report.status)
