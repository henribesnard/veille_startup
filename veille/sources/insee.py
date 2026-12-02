"""INSEE API (melodi) - indicateurs macro France."""
from __future__ import annotations

from .base import HttpClient, RawItem, SourceSpec

INDICATEURS = {
    "population": "TC POP1NBR annual",
    "chomage": "CHOMAGE TRIM SPF",
}


def fetch(spec: SourceSpec, client: HttpClient, **params) -> list[RawItem]:
    items = []
    resp = client.get(
        "https://api.insee.fr/api/v1/statistics/series",
        params={"indicateur": "POP1NBR", "serie": "INSEE"},
    )
    if resp.status_code == 200:
        data = resp.json()
        items.append(RawItem(
            source_id=spec.id, title="INSEE - séries démographie/emploi (conjoncture)",
            url="https://api.insee.fr/api/v1/statistics/series",
            text=str(data)[:3000],
        ))
    return items
