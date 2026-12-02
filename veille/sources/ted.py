"""TED (marchés publics européens) - API eForms."""
from __future__ import annotations

from .base import HttpClient, RawItem, SourceSpec


def fetch(spec: SourceSpec, client: HttpClient, **params) -> list[RawItem]:
    resp = client.client.post(
        "https://api.ted.europa.eu/api/notices/search",
        json={"query": "CPV:72000000", "page": 1, "pageSize": 20, "onlyLatestVersion": True})
    items = []
    for n in resp.json().get("notices", [])[:20]:
        items.append(RawItem(
            source_id=spec.id,
            title=n.get("title", ""),
            url=f"https://ted.europa.eu/udl?uri=TED:NOTICE:{n.get('notice-id', '')}",
            text=(n.get("description") or "")[:2000],
        ))
    return items
