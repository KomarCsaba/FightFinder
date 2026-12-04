"""Images of timetables (posters, Facebook images) via Tesseract OCR.

OCR output is never trusted blindly: the pipeline marks results `uncertain`
(see DataSource.kind == image) so a moderator or the owner confirms them."""

import io

from app.collectors.base import RawClass
from app.collectors.parsers.text_lines import parse_text


def ocr_image(content: bytes, lang: str = "hun+eng") -> str:
    import pytesseract
    from PIL import Image, ImageOps

    img = Image.open(io.BytesIO(content))
    img = ImageOps.grayscale(img)
    if img.width < 1600:  # small posters OCR much better upscaled
        scale = 1600 / img.width
        img = img.resize((int(img.width * scale), int(img.height * scale)))
    return pytesseract.image_to_string(img, lang=lang, config="--psm 6")


def parse_image(content: bytes, lang: str = "hun+eng") -> list[RawClass]:
    return parse_text(ocr_image(content, lang))
