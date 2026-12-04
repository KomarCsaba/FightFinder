"""Pages that build their timetable with JavaScript, rendered in headless Chromium.

Same rules as the plain fetcher: robots.txt, public addresses only (checked for every
request the page makes), no logins, cookies or form submissions, hard time limits."""

import os

from app.collectors.fetcher import FetchError, SafeFetcher, check_url
from app.core.config import get_settings

BLOCKED_TYPES = {"image", "media", "font"}


def render(url: str, wait_for: str | None = None, timeout_ms: int = 20_000) -> bytes:
    from playwright.sync_api import sync_playwright

    if not SafeFetcher().allowed_by_robots(url):
        raise FetchError(f"Disallowed by robots.txt: {url}")
    check_url(url)

    def guard(route):
        req = route.request
        if req.resource_type in BLOCKED_TYPES:
            return route.abort()
        try:
            check_url(req.url)
        except FetchError:
            return route.abort()
        return route.continue_()

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get("FF_CHROMIUM_PATH") or None)
        try:
            ctx = browser.new_context(
                user_agent=get_settings().collector_user_agent,
                java_script_enabled=True,
                accept_downloads=False,
                service_workers="block",
            )
            page = ctx.new_page()
            page.route("**/*", guard)
            page.goto(url, wait_until="networkidle", timeout=timeout_ms)
            if wait_for:
                page.wait_for_selector(wait_for, timeout=timeout_ms)
            html = page.content()
        finally:
            browser.close()
    data = html.encode()
    if len(data) > get_settings().collector_max_bytes:
        raise FetchError("Rendered page too large")
    return data
