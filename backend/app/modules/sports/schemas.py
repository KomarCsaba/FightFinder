from app.core.schemas import ApiModel


class SportOut(ApiModel):
    id: int
    slug: str
    name_hu: str
    name_en: str
    color: str
    category_slug: str
    parent_slug: str | None = None
    description_hu: str | None = None
    description_en: str | None = None
    aliases: list[str] = []


class SportCategoryOut(ApiModel):
    slug: str
    name_hu: str
    name_en: str
    sports: list[SportOut]


class SportRef(ApiModel):
    slug: str
    name_hu: str
    name_en: str
    color: str
