"""Polite, SSRF-safe HTTP fetching for collectors.

* only http/https, only public IP addresses (no localhost, private, link-local,
  metadata endpoints) – checked after DNS resolution and on every redirect
* honours robots.txt for our user agent
* timeouts and a hard response-size cap
* never sends credentials and never tries to get past logins or access controls
"""

import ipaddress
import socket
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import httpx

from app.core.config import get_settings


class FetchError(Exception):
    pass


def _assert_public(host: str) -> None:
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror as e:
        raise FetchError(f"DNS resolution failed for {host}") from e
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if not ip.is_global or ip.is_multicast:
            raise FetchError(f"Refusing non-public address {ip} for {host}")


def check_url(url: str) -> None:
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise FetchError(f"Unsupported URL: {url}")
    if parts.username or parts.password:
        raise FetchError("Credentials in URLs are not allowed")
    _assert_public(parts.hostname)


class SafeFetcher:
    MAX_REDIRECTS = 5

    def __init__(self, client: httpx.Client | None = None):
        s = get_settings()
        self.ua = s.collector_user_agent
        self.max_bytes = s.collector_max_bytes
        self.client = client or httpx.Client(
            timeout=s.collector_timeout_seconds,
            follow_redirects=False,
            headers={"User-Agent": self.ua},
        )
        self._robots: dict[str, RobotFileParser] = {}

    def allowed_by_robots(self, url: str) -> bool:
        parts = urlsplit(url)
        base = f"{parts.scheme}://{parts.netloc}"
        if base not in self._robots:
            rp = RobotFileParser()
            try:
                body = self._get_raw(urljoin(base, "/robots.txt"))
                rp.parse(body.decode("utf-8", "replace").splitlines())
            except FetchError:
                rp.parse([])  # no robots.txt -> allowed
            self._robots[base] = rp
        return self._robots[base].can_fetch(self.ua, url)

    def _get_raw(self, url: str) -> bytes:
        for _ in range(self.MAX_REDIRECTS + 1):
            check_url(url)
            with self.client.stream("GET", url) as r:
                if r.is_redirect:
                    url = urljoin(url, r.headers["location"])
                    continue
                if r.status_code != 200:
                    raise FetchError(f"HTTP {r.status_code} for {url}")
                buf = bytearray()
                for chunk in r.iter_bytes():
                    buf.extend(chunk)
                    if len(buf) > self.max_bytes:
                        raise FetchError("Response too large")
                return bytes(buf)
        raise FetchError("Too many redirects")

    def get(self, url: str) -> bytes:
        if not self.allowed_by_robots(url):
            raise FetchError(f"Disallowed by robots.txt: {url}")
        return self._get_raw(url)
