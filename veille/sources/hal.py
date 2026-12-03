"""HAL API (archive ouverte française)."""
from __future__ import annotations

import datetime as dt

from .base import HttpClient, RawItem, SourceSpec


def fetch(spec: SourceSpec, client: HttpClient, **params) -> list[RawItem]:
    resp = client.get(spec.url)
    items = []
    for d in resp.json().get("response", {}).get("docs", [])[:30]:
        title = d.get("title_s", [""])[0] if isinstance(d.get("title_s"), list) else d.get("title_s", "")
        abstract = d.get("abstract_s", "")
        abstract = abstract[0] if isinstance(abstract, list) else abstract
        items.append(RawItem(
            source_id=spec.id, title=title, url=d.get("uri_s", ""), text=(abstract or "")[:3000],
            date=dt.datetime.fromisoformat(d["submittedDate_s"].replace("Z", "+00:00")) if d.get("submittedDate_s") else None,
        ))
    return items
