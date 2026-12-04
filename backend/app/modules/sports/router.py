from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database.session import get_db
from app.modules.sports.models import Sport, SportCategory
from app.modules.sports.schemas import SportCategoryOut, SportOut
from app.modules.sports.service import resolve_sport

router = APIRouter(prefix="/sports", tags=["sports"])


def to_out(s: Sport) -> SportOut:
    return SportOut(
        id=s.id,
        slug=s.slug,
        name_hu=s.name_hu,
        name_en=s.name_en,
        color=s.color,
        category_slug=s.category.slug,
        parent_slug=s.parent.slug if s.parent else None,
        description_hu=s.description_hu,
        description_en=s.description_en,
        aliases=[a.alias for a in s.aliases],
    )


@router.get("", response_model=list[SportCategoryOut])
def list_sports(db: Session = Depends(get_db)):
    cats = db.scalars(
        select(SportCategory)
        .options(selectinload(SportCategory.sports).selectinload(Sport.aliases))
        .order_by(SportCategory.sort_order)
    )
    return [
        SportCategoryOut(
            slug=c.slug,
            name_hu=c.name_hu,
            name_en=c.name_en,
            sports=[to_out(s) for s in sorted(c.sports, key=lambda s: s.name_en)],
        )
        for c in cats
    ]


@router.get("/resolve", response_model=SportOut)
def resolve(q: str = Query(min_length=1, max_length=80), db: Session = Depends(get_db)):
    """Resolve free text / synonyms ('thai box') to the canonical sport."""
    sport = resolve_sport(db, q)
    if not sport:
        raise HTTPException(404, "Unknown sport")
    return to_out(sport)


@router.get("/{slug}", response_model=SportOut)
def get_sport(slug: str, db: Session = Depends(get_db)):
    sport = db.scalar(select(Sport).where(Sport.slug == slug))
    if not sport:
        raise HTTPException(404, "Sport not found")
    return to_out(sport)
