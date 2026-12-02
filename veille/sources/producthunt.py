"""Product Hunt API GraphQL v2 (token développeur requis pour la production)."""
from __future__ import annotations

import datetime as dt

from ..config import get_settings
from .base import HttpClient, RawItem, SourceSpec

_QUERY = """
query { posts(first: 20, order: VOTES) { edges { node { name tagline url votesCount createdAt } } } }
"""


def fetch(spec: SourceSpec, client: HttpClient, **params) -> list[RawItem]:
    s = get_settings()
    if not s.producthunt_token:
        return []
    resp = client.post(spec.url, json_body={"query": _QUERY},
                       headers={"Authorization": f"Bearer {s.producthunt_token}"})
    items = []
    for edge in resp.json().get("data", {}).get("posts", {}).get("edges", []):
        n = edge["node"]
        items.append(RawItem(
            source_id=spec.id, title=n.get("name", ""), url=n.get("url", ""),
            text=n.get("tagline", ""),
            date=dt.datetime.fromisoformat(n["createdAt"].replace("Z", "+00:00")) if n.get("createdAt") else None,
            meta={"votes": n.get("votesCount", 0)},
        ))
    return items
