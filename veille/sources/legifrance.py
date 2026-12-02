"""Légifrance / PISTE : JORF du jour via l'API officielle PISTE (data.gouv)."""
from __future__ import annotations

import datetime as dt

from .base import HttpClient, RawItem, SourceSpec


def fetch_jorf(spec: SourceSpec, client: HttpClient, **params) -> list[RawItem]:
    today = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    resp = client.get(
        "https://www.legifrance.gouv.fr/jorf/jo",
        params={"dateSelection": "jour", "champ": "ALL"},
    )
    items = []
    try:
        data = resp.json()
        for art in data if isinstance(data, list) else data.get("articles", [])[:50]:
            items.append(RawItem(
                source_id=spec.id,
                title=art.get("titre", art.get("title", "")),
                url=f"https://www.legifrance.gouv.fr/jorf/id/{art.get('id', '')}",
                text=(art.get("texte", art.get("contenu", "")) or "")[:3000],
                date=dt.datetime.now(dt.timezone.utc),
            ))
    except Exception:
        pass
    return items
