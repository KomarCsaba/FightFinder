"""Excel (.xlsx) and CSV timetables."""

import csv
import io

from openpyxl import load_workbook

from app.collectors.base import RawClass
from app.collectors.parsers.tabular import parse_any_rows


def xlsx_rows(content: bytes, sheet: str | None = None) -> list[list[str | None]]:
    wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    ws = wb[sheet] if sheet else wb.worksheets[0]
    rows = []
    for row in ws.iter_rows(values_only=True):
        rows.append([_fmt(v) for v in row])
    wb.close()
    return rows


def _fmt(v) -> str | None:
    from datetime import datetime, time

    if v is None:
        return None
    if isinstance(v, time | datetime):
        return v.strftime("%H:%M")
    return str(v)


def parse_xlsx(content: bytes, sheet: str | None = None) -> list[RawClass]:
    return parse_any_rows(xlsx_rows(content, sheet))


def decode_text(content: bytes) -> str:
    for enc in ("utf-8-sig", "cp1250", "latin-1"):  # Hungarian Excel exports use cp1250
        try:
            return content.decode(enc)
        except UnicodeDecodeError:
            continue
    return content.decode("utf-8", "replace")


def csv_rows(content: bytes) -> list[list[str]]:
    text = decode_text(content)
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    return [row for row in csv.reader(io.StringIO(text), dialect)]


def parse_csv(content: bytes) -> list[RawClass]:
    return parse_any_rows(csv_rows(content))
