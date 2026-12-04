"""Adapter defined by data instead of code (DataSource.config), so most new sources
need no deployment: an admin picks the format and, if needed, a CSS selector.

Example configs:
    {"parser": "html_grid", "selector": "table.orarend"}
    {"parser": "html_records", "selector": "#schedule table", "render_js": true}
    {"parser": "pdf"}
    {"parser": "image", "ocr_lang": "hun+eng"}
    {"parser": "xlsx", "sheet": "Órarend"}
"""

from typing import Literal

from bs4 import BeautifulSoup
from pydantic import BaseModel, Field

from app.collectors.base import Adapter, RawClass
from app.collectors.parsers import tabular
from app.core.enums import SourceKind, VerificationStatus

ParserName = Literal[
    "html_grid", "html_records", "html_text", "pdf", "image", "xlsx", "csv", "text"
]

KIND = {
    "html_grid": SourceKind.HTML,
    "html_records": SourceKind.HTML,
    "html_text": SourceKind.HTML,
    "pdf": SourceKind.PDF,
    "image": SourceKind.IMAGE,
    "xlsx": SourceKind.SPREADSHEET,
    "csv": SourceKind.CSV,
    "text": SourceKind.HTML,
}


class SourceConfig(BaseModel):
    parser: ParserName
    selector: str | None = Field(None, max_length=300)
    render_js: bool = False
    wait_for: str | None = Field(None, max_length=300)
    sheet: str | None = Field(None, max_length=100)
    default_location: str | None = Field(None, max_length=200)
    ocr_lang: str = Field("hun+eng", pattern=r"^[a-z_]{3,8}(\+[a-z_]{3,8})*$")


def html_table_rows(html: bytes | str, selector: str | None) -> list[list[str]]:
    soup = BeautifulSoup(html, "lxml")
    table = soup.select_one(selector or "table")
    if table is None:
        return []
    if table.name != "table":
        table = table.find("table") or table
    rows = []
    for tr in table.find_all("tr"):
        rows.append([c.get_text("\n", strip=True) for c in tr.find_all(["td", "th"])])
    return rows


def html_text(html: bytes | str, selector: str | None) -> str:
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    node = soup.select_one(selector) if selector else soup.body or soup
    return node.get_text("\n", strip=True) if node else ""


class ConfiguredAdapter(Adapter):
    key = "configured"

    def __init__(self, config: dict):
        self.config = SourceConfig.model_validate(config)
        self.kind = KIND[self.config.parser]
        self.default_location_slug = self.config.default_location
        # OCR output always needs a human check before it is shown as verified.
        self.trust = (
            VerificationStatus.UNCERTAIN
            if self.config.parser == "image"
            else VerificationStatus.SOURCE_VERIFIED
        )

    def fetch(self, url: str) -> bytes:
        if self.config.render_js:
            from app.collectors.parsers.js_page import render

            return render(url, self.config.wait_for)
        return super().fetch(url)

    def parse(self, content: bytes) -> list[RawClass]:
        c = self.config
        match c.parser:
            case "html_grid":
                return tabular.parse_grid_rows(html_table_rows(content, c.selector))
            case "html_records":
                return tabular.parse_record_rows(html_table_rows(content, c.selector))
            case "html_text":
                from app.collectors.parsers.text_lines import parse_text

                return parse_text(html_text(content, c.selector))
            case "text":
                from app.collectors.parsers.spreadsheet import decode_text
                from app.collectors.parsers.text_lines import parse_text

                return parse_text(decode_text(content))
            case "pdf":
                from app.collectors.parsers.pdf import parse_pdf

                return parse_pdf(content, c.ocr_lang)
            case "image":
                from app.collectors.parsers.ocr import parse_image

                return parse_image(content, c.ocr_lang)
            case "xlsx":
                from app.collectors.parsers.spreadsheet import parse_xlsx

                return parse_xlsx(content, c.sheet)
            case "csv":
                from app.collectors.parsers.spreadsheet import parse_csv

                return parse_csv(content)
        raise ValueError(c.parser)
