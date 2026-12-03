"""Hugging Face Papers API publique."""
from __future__ import annotations

import datetime as dt

from .base import HttpClient, RawItem, SourceSpec


def fetch_papers(spec: SourceSpec, client: HttpClient, **params) -> list[RawItem]:
    resp = client.get(spec.url)
    items = []
    for p in resp.json()[:30]:
        paper = p.get("paper", {})
        items.append(RawItem(
            source_id=spec.id,
            title=(paper.get("title") or p.get("title") or ""),
            url=f"https://huggingface.co/papers/{paper.get('id', '')}",
            text=(paper.get("abstract") or "")[:3000],
            date=dt.datetime.fromisoformat(p["publishedAt"].replace("Z", "+00:00")) if p.get("publishedAt") else None,
            meta={"upvotes": p.get("upvotes", 0)},
        ))
    return items
