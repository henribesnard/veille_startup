"""OpenAlex API (gratuite, polite pool avec mail)."""
from __future__ import annotations

import datetime as dt

from .base import HttpClient, RawItem, SourceSpec


def fetch(spec: SourceSpec, client: HttpClient, **params) -> list[RawItem]:
    resp = client.get(spec.url, params={**params, "mailto": "veille@example.local"})
    items = []
    for w in resp.json().get("results", [])[:25]:
        inv = w.get("abstract_inverted_index") or {}
        abstract = " ".join(sorted(((pos, word) for word, poss in inv.items() for pos in poss)) and
                            [word for word, poss in sorted(inv.items(), key=lambda kv: min(kv[1])) for _ in poss])[:800]
        items.append(RawItem(
            source_id=spec.id, title=w.get("title", ""), url=w.get("doi") or w.get("id", ""),
            text=abstract,
            date=dt.datetime.fromisoformat(w["publication_date"] + "T00:00:00+00:00") if w.get("publication_date") else None,
            meta={"year": w.get("publication_year"), "citations": w.get("cited_by_count")},
        ))
    return items
