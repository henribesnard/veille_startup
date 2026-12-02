"""Client HTTP partagé : respecte robots.txt pour les pages web (les API officielles
et flux RSS sont exemptés), envoie un User-Agent identifiable, limite le débit.
Aucune donnée personnelle n'est collectée (RGPD)."""
from __future__ import annotations

import time
import urllib.robotparser
from dataclasses import dataclass, field
from datetime import datetime
from urllib.parse import urlparse

import httpx

from ..config import get_settings


@dataclass
class RawItem:
    """Item brut remonté par une source, avant normalisation en Signal."""
    source_id: str
    title: str
    url: str
    text: str
    date: datetime | None = None
    meta: dict = field(default_factory=dict)


@dataclass
class SourceSpec:
    id: str
    nom: str
    methode: str  # rss | api | web_search | mcp
    url: str
    frequence: str
    agent: str
    fetch: str | None = None
    params: dict = field(default_factory=dict)


_ROBOTS: dict[str, urllib.robotparser.RobotFileParser | None] = {}
_LAST_CALL: dict[str, float] = {}


class HttpClient:
    def __init__(self):
        s = get_settings()
        self.client = httpx.Client(
            timeout=30, follow_redirects=True,
            headers={"User-Agent": s.user_agent})
        self.min_interval = 1.0 if not s.mode_economie else 2.5

    def _robots_ok(self, url: str) -> bool:
        host = urlparse(url).netloc
        if host not in _ROBOTS:
            rp = urllib.robotparser.RobotFileParser()
            rp.set_url(f"https://{host}/robots.txt")
            try:
                rp.read()
            except Exception:
                rp = None
            _ROBOTS[host] = rp
        rp = _ROBOTS[host]
        s = get_settings()
        return rp is None or rp.can_fetch(s.user_agent, url)

    def get(self, url: str, *, respect_robots: bool = False, params: dict | None = None) -> httpx.Response:
        host = urlparse(url).netloc
        delta = time.time() - _LAST_CALL.get(host, 0)
        if delta < self.min_interval:
            time.sleep(self.min_interval - delta)
        _LAST_CALL[host] = time.time()
        if respect_robots and not self._robots_ok(url):
            raise PermissionError(f"robots.txt interdit {url}")
        return self.client.get(url, params=params)

    def post(self, url: str, *, json_body: dict | None = None, headers: dict | None = None) -> httpx.Response:
        return self.client.post(url, json=json_body, headers=headers or {})


def load_registry() -> list[SourceSpec]:
    from ..config import get_sources_registry
    return [SourceSpec(**s) for s in get_sources_registry()]


def fetch_source(spec: SourceSpec, client: HttpClient | None = None) -> list[RawItem]:
    from .registry import run_source
    return run_source(spec, client or HttpClient())
