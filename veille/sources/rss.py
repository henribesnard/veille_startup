"""Fetcher RSS générique (feedparser) pour les sources methode=rss sans fetch explicite."""
from __future__ import annotations

import datetime as dt

import feedparser

from .base import HttpClient, RawItem, SourceSpec


def fetch_rss(spec: SourceSpec, client: HttpClient, **params) -> list[RawItem]:
    resp = client.get(spec.url)
    feed = feedparser.parse(resp.content)
    items = []
    for e in feed.entries[:50]:
        parsed = e.get("published_parsed") or e.get("updated_parsed")
        date = dt.datetime(*parsed[:6]) if parsed else None
        items.append(RawItem(
            source_id=spec.id,
            title=e.get("title", ""),
            url=e.get("link", ""),
            text=(e.get("summary") or e.get("description") or "")[:4000],
            date=date,
        ))
    return items
