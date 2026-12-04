"""PDF timetables (PyMuPDF): real tables first, then the text layer.

Scanned PDFs without a text layer are rendered to images and sent through OCR."""

import pymupdf

from app.collectors.base import RawClass
from app.collectors.parsers.tabular import parse_any_rows
from app.collectors.parsers.text_lines import parse_text

MAX_PAGES = 10


def parse_pdf(content: bytes, ocr_lang: str = "hun+eng") -> list[RawClass]:
    with pymupdf.open(stream=content, filetype="pdf") as doc:
        pages = list(doc)[:MAX_PAGES]
        out: list[RawClass] = []
        for page in pages:
            for table in page.find_tables().tables:
                out += parse_any_rows(table.extract())
        if out:
            return out
        text = "\n".join(page.get_text("text", sort=True) for page in pages)
        if text.strip():
            return parse_text(text)
        # no text layer: scanned document
        from app.collectors.parsers.ocr import ocr_image

        images = [page.get_pixmap(dpi=200).tobytes("png") for page in pages]
        return parse_text("\n".join(ocr_image(img, ocr_lang) for img in images))
