"""CORDIS (projets UE financés) et portail EIC Funding & Tenders (via recherche web en complément)."""
from __future__ import annotations

import datetime as dt

from .base import HttpClient, RawItem, SourceSpec


def fetch(spec: SourceSpec, client: HttpClient, **params) -> list[RawItem]:
    resp = client.get("https://cordis.europa.eu/api/projects",
                      params={"locale": "fr", "pageSize": 20, "sort": "startDate desc"})
    items = []
    for p in resp.json().get("results", [])[:20]:
        items.append(RawItem(
            source_id=spec.id,
            title=p.get("title", ""),
            url=f"https://cordis.europa.eu/project/id/{p.get('id', '')}",
            text=(p.get("objective") or "")[:3000],
            date=dt.datetime.fromisoformat(p["startDate"].replace("Z", "+00:00")) if p.get("startDate") else None,
            meta={"programme": p.get("programme", {}).get("code") if isinstance(p.get("programme"), dict) else None},
        ))
    return items


def fetch_eic(spec: SourceSpec, client: HttpClient, **params) -> list[RawItem]:
    resp = client.get("https://api.tech.ec.europa.eu/funding-tenders/opportunities",
                      params={"programme": "HE", "perPage": 20})
    data = resp.json() if resp.status_code == 200 else {}
    items = []
    for o in data.get("results", data if isinstance(data, list) else [])[:20]:
        items.append(RawItem(
            source_id=spec.id, title=o.get("title", ""), url=o.get("url", ""),
            text=(o.get("description") or o.get("summary") or "")[:3000],
        ))
    return items
