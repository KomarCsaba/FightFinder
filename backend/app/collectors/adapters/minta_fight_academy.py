"""Example adapter for the fictional sample gym (grid-layout HTML timetable).

Real adapters follow the same shape. Before enabling one, the source's terms of use
and robots.txt are reviewed and recorded in data/source-registry/."""

from app.collectors.base import Adapter, RawClass, register
from app.collectors.parsers.html_table import parse_grid
from app.core.enums import SourceKind


@register
class MintaFightAcademyAdapter(Adapter):
    key = "minta_fight_academy"
    kind = SourceKind.HTML
    default_location_slug = "minta-fight-academy-erzsebetvaros"

    def parse(self, content: bytes) -> list[RawClass]:
        return parse_grid(content, "table.timetable")
