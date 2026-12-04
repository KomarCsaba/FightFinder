"""Minimal RFC 5545 writer: one VEVENT per dated occurrence (cancellations included as
STATUS:CANCELLED so calendar apps update instead of silently keeping stale events)."""

from datetime import UTC, datetime

from app.core.timeutil import BUDAPEST


def _esc(text: str) -> str:
    """RFC 5545 TEXT escaping."""
    out = text.replace("\\", "\\\\")
    for ch in ";,":
        out = out.replace(ch, "\\" + ch)
    return out.replace("\n", "\\n")


def _fold(line: str) -> str:
    raw = line.encode()
    if len(raw) <= 75:
        return line
    parts, cur = [], b""
    for ch in line:
        b = ch.encode()
        if len(cur) + len(b) > (75 if not parts else 74):
            parts.append(cur.decode())
            cur = b""
        cur += b
    parts.append(cur.decode())
    return "\r\n ".join(parts)


def _utc(dt: datetime) -> str:
    return dt.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


def build_calendar(name: str, events: list[dict], now: datetime | None = None) -> str:
    now = now or datetime.now(UTC)
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//FightFinder//Training plan//HU",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{_esc(name)}",
        "X-WR-TIMEZONE:Europe/Budapest",
        "REFRESH-INTERVAL;VALUE=DURATION:PT6H",
    ]
    for e in events:
        start = datetime.combine(e["date"], e["start"], tzinfo=BUDAPEST)
        end = datetime.combine(e["date"], e["end"], tzinfo=BUDAPEST)
        lines += [
            "BEGIN:VEVENT",
            f"UID:ff-{e['template_id']}-{e['date'].isoformat()}@fightfinder",
            f"DTSTAMP:{_utc(now)}",
            f"DTSTART:{_utc(start)}",
            f"DTEND:{_utc(end)}",
            f"SUMMARY:{_esc(e['summary'])}",
            f"LOCATION:{_esc(e['location'])}",
            f"DESCRIPTION:{_esc(e.get('description', ''))}",
            f"STATUS:{'CANCELLED' if e.get('cancelled') else 'CONFIRMED'}",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return "\r\n".join(_fold(line) for line in lines) + "\r\n"
