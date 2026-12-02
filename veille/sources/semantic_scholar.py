"""Semantic Scholar Graph API (clé optionnelle pour plus de débit)."""
from __future__ import annotations

import datetime as dt

from .base import HttpClient, RawItem, SourceSpec


def fetch(spec: SourceSpec, client: HttpClient, **params) -> list[RawItem]:
    resp = client.get(spec.url)
    items = []
    for p in resp.json().get("data", [])[:20]:
        items.append(RawItem(
            source_id=spec.id, title=p.get("title", ""),
            url=p.get("url") or f"https://doi.org/{p.get('externalIds', {}).get('DOI', '')}",
            text=(p.get("abstract") or "")[:3000],
            date=dt.datetime(int(p.get("year") or 2024), 1, 1, tzinfo=dt.timezone.utc),
            meta={"year": p.get("year"), "citations": p.get("citationCount")},
        ))
    return items
