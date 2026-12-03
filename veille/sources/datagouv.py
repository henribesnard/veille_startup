"""data.gouv.fr - jeux de données récemment publiés."""
from __future__ import annotations

import datetime as dt

from .base import HttpClient, RawItem, SourceSpec


def fetch(spec: SourceSpec, client: HttpClient, **params) -> list[RawItem]:
    resp = client.get(spec.url, params={"page_size": 30, "sort": "-created"})
    data = resp.json()
    if isinstance(data, dict):  # API v2 : {"data": [...]} ; sinon erreur/rate-limit
        data = data.get("data", [])
    if not isinstance(data, list):
        return []
    items = []
    for d in data[:30]:
        items.append(RawItem(
            source_id=spec.id, title=d.get("title", ""),
            url=d.get("page", ""), text=(d.get("description") or "")[:2000],
            date=dt.datetime.fromisoformat(d["created"].replace("Z", "+00:00")) if d.get("created") else None,
            meta={"organisation": (d.get("organization") or {}).get("name", "")},
        ))
    return items
