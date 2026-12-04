from difflib import SequenceMatcher

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.text import normalize_key
from app.modules.sports.models import Sport, SportAlias


def resolve_sport(db: Session, query: str, min_ratio: float = 0.8) -> Sport | None:
    """Map free text ('thai box', 'Thaibox', 'muay-thai') to a canonical sport.

    Exact alias/slug match first; then a fuzzy fallback for typos. In production the
    fuzzy step runs in PostgreSQL with pg_trgm similarity() on sport_aliases.normalized.
    """
    key = normalize_key(query)
    if not key:
        return None
    alias = db.scalar(select(SportAlias).where(SportAlias.normalized == key))
    if alias:
        return alias.sport
    for sport in db.scalars(select(Sport)):
        if key in (
            normalize_key(sport.slug),
            normalize_key(sport.name_hu),
            normalize_key(sport.name_en),
        ):
            return sport

    best: tuple[float, Sport | None] = (0.0, None)
    for a in db.scalars(select(SportAlias).options(selectinload(SportAlias.sport))):
        ratio = SequenceMatcher(None, key, a.normalized).ratio()
        if ratio > best[0]:
            best = (ratio, a.sport)
    return best[1] if best[0] >= min_ratio else None


def descendant_ids(db: Session, sport_ids: set[int]) -> set[int]:
    """Searching 'BJJ' should also return 'No-Gi' classes (child sports)."""
    rows = db.execute(select(Sport.id, Sport.parent_id)).all()
    children: dict[int, list[int]] = {}
    for sid, pid in rows:
        if pid is not None:
            children.setdefault(pid, []).append(sid)
    result = set(sport_ids)
    stack = list(sport_ids)
    while stack:
        for child in children.get(stack.pop(), []):
            if child not in result:
                result.add(child)
                stack.append(child)
    return result


def sport_ids_from_slugs_or_text(db: Session, values: list[str]) -> set[int]:
    ids: set[int] = set()
    for v in values:
        sport = db.scalar(select(Sport).where(Sport.slug == v)) or resolve_sport(db, v)
        if sport:
            ids.add(sport.id)
    return descendant_ids(db, ids) if ids else ids
