"""Eurostat API REST (dissemination statistics)."""
from __future__ import annotations

from .base import HttpClient, RawItem, SourceSpec


def fetch(spec: SourceSpec, client: HttpClient, **params) -> list[RawItem]:
    resp = client.get(spec.url, params={"format": "JSON", "lang": "FR"})
    items = []
    if resp.status_code == 200:
        items.append(RawItem(
            source_id=spec.id, title="Eurostat - PIB UE (nama_10_gdp)",
            url=spec.url, text=resp.text[:3000]))
    return items
