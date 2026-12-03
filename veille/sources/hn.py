"""Hacker News API officielle (github.com/HackerNews/API)."""
from __future__ import annotations

import datetime as dt

from .base import HttpClient, RawItem, SourceSpec

_BASE = "https://hacker-news.firebaseio.com/v0"


def _items(spec: SourceSpec, client: HttpClient, path: str) -> list[RawItem]:
    ids = client.get(spec.url).json()[:30]
    items = []
    for iid in ids:
        it = client.get(f"{_BASE}/item/{iid}.json").json()
        if not it or it.get("type") not in ("story", "job"):
            continue
        items.append(RawItem(
            source_id=spec.id,
            title=it.get("title", ""),
            url=it.get("url") or f"https://news.ycombinator.com/item?id={iid}",
            text=(it.get("text") or "")[:3000],
            date=dt.datetime.fromtimestamp(it.get("time", 0), dt.timezone.utc) if it.get("time") else None,
            meta={"score": it.get("score", 0), "descendants": it.get("descendants", 0), "hn_id": iid},
        ))
    return items


def fetch_ask(spec: SourceSpec, client: HttpClient) -> list[RawItem]:
    return _items(spec, client, "askstories")


def fetch_show(spec: SourceSpec, client: HttpClient) -> list[RawItem]:
    return _items(spec, client, "showstories")
