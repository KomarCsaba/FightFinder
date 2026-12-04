"""E-mail delivery behind a tiny interface, so the app runs without any provider key:
`console` logs the message, `memory` keeps it for tests, `resend` sends for real."""

import logging
from dataclasses import dataclass
from typing import Protocol

import httpx

from app.core.config import get_settings

log = logging.getLogger("fightfinder.email")


@dataclass
class EmailMessage:
    to: str
    subject: str
    text: str
    html: str | None = None


class EmailBackend(Protocol):
    def send(self, msg: EmailMessage) -> None: ...


class ConsoleBackend:
    def send(self, msg: EmailMessage) -> None:
        log.info("e-mail (not sent, no provider configured) to=%s subject=%s", msg.to, msg.subject)


class MemoryBackend:
    outbox: list[EmailMessage] = []

    def send(self, msg: EmailMessage) -> None:
        self.outbox.append(msg)


class ResendBackend:
    def __init__(self, api_key: str, sender: str):
        self.api_key, self.sender = api_key, sender

    def send(self, msg: EmailMessage) -> None:
        r = httpx.post(
            "https://api.resend.com/emails",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={
                "from": self.sender,
                "to": [msg.to],
                "subject": msg.subject,
                "text": msg.text,
                **({"html": msg.html} if msg.html else {}),
            },
            timeout=15,
        )
        r.raise_for_status()


def get_email_backend() -> EmailBackend:
    s = get_settings()
    kind = s.email_backend
    if kind == "auto":
        kind = "resend" if s.resend_api_key else "console"
    if kind == "resend":
        if not s.resend_api_key:
            raise RuntimeError("FF_EMAIL_BACKEND=resend needs FF_RESEND_API_KEY")
        return ResendBackend(s.resend_api_key, s.email_from)
    if kind == "memory":
        return MemoryBackend()
    return ConsoleBackend()
