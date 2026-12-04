"""Regenerates the binary collector fixtures (fictional sample gym only).

    cd backend && .venv/bin/python ../data/fixtures/generate.py
"""

import csv
import io
from datetime import time
from pathlib import Path

import pymupdf
from openpyxl import Workbook

HERE = Path(__file__).resolve().parent

GRID_HTML = """
<style>table{border-collapse:collapse;font:11pt sans-serif}td,th{border:1px solid #000;padding:4px}</style>
<h2>Minta Fight Academy – órarend</h2>
<table>
<tr><th>Időpont</th><th>Hétfő</th><th>Kedd</th><th>Szerda</th><th>Csütörtök</th></tr>
<tr><td>18:00-19:30</td><td>Muay Thai kezdő</td><td>BJJ gi</td><td>Muay Thai kezdő</td><td>BJJ nogi</td></tr>
<tr><td>19:30-21:00</td><td>MMA haladó</td><td></td><td>Kickbox</td><td>MMA sparring</td></tr>
</table>
"""

TEXT_SCHEDULE = """Minta Fight Academy
Heti órarend – 2026 ősz

HÉTFŐ
18:00-19:30 Muay Thai kezdő
19:30-21:00 MMA haladó

KEDD
18:00-19:30 BJJ gi

Szerda: 18.00–19.30 Muay Thai kezdő
Csütörtök 19:30-21:00 MMA sparring

Bérletárak a recepción.
"""


def pdfs():
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_htmlbox(pymupdf.Rect(36, 36, 560, 400), GRID_HTML)
    doc.save(HERE / "minta_table.pdf")
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_htmlbox(
        pymupdf.Rect(36, 36, 560, 800),
        "<pre style='font:11pt sans-serif'>" + TEXT_SCHEDULE + "</pre>",
    )
    doc.save(HERE / "minta_text.pdf")


def xlsx():
    wb = Workbook()
    ws = wb.active
    ws.title = "Órarend"
    ws.append(["Minta Fight Academy"])
    ws.append([])
    ws.append(["Nap", "Kezdés", "Vége", "Edzés", "Edző", "Szint"])
    ws.append(["Hétfő", time(18), time(19, 30), "Muay Thai", "Kovács Béla", "kezdő"])
    ws.append([None, time(19, 30), time(21), "MMA", "Nagy Anna", "haladó"])
    ws.append(["Kedd", time(18), time(19, 30), "BJJ gi", None, None])
    ws.append(["Csütörtök", time(19, 30), time(21), "MMA sparring", "Nagy Anna", None])
    wb.save(HERE / "minta_schedule.xlsx")


def csv_file():
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow(["Nap", "Időpont", "Óra neve", "Edző"])
    w.writerow(["Hétfő", "18:00-19:30", "Muay Thai kezdő", "Kovács Béla"])
    w.writerow(["Kedd", "18:00-19:30", "BJJ gi", ""])
    w.writerow(["Szerda", "18:00-19:30", "Muay Thai kezdő", "Kovács Béla"])
    (HERE / "minta_schedule.csv").write_bytes(buf.getvalue().encode("cp1250"))


def poster():
    from playwright.sync_api import sync_playwright

    html = (
        "<body style='margin:0;width:900px;padding:40px;background:#fff;"
        "font:30px Arial, sans-serif;line-height:1.5'>"
        + "".join(f"<div>{line or '&nbsp;'}</div>" for line in TEXT_SCHEDULE.splitlines())
        + "</body>"
    )
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path="/opt/pw-browsers/chromium")
        page = b.new_page(viewport={"width": 980, "height": 900})
        page.set_content(html)
        page.screenshot(path=HERE / "minta_poster.png", full_page=True)
        b.close()


if __name__ == "__main__":
    pdfs()
    xlsx()
    csv_file()
    poster()
