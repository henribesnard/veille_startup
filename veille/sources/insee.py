"""§2 — INSEE : API Sirene v3 (point d'accès public documenté, api.insee.fr/api/sirene/v3).
Utilisé pour la taille de cible B2B : nombre d'unités légales par code NAF (ex: 70.22 conseil informatique)."""
from __future__ import annotations

from ..config import get_settings
from .base import HttpClient, RawItem, SourceSpec


def fetch(spec: SourceSpec, client: HttpClient, **params) -> list[RawItem]:
    items = []
    # Nombre d'unités légales actives du conseil informatique (NAF 70.22) — cible B2B France
    resp = client.client.get(
        "https://portail-api.insee.fr/api/sirene/v3/unites_legales",
        params={"q": "activitePrincipaleUniteLegale:70.22*", "nombre": 0},
        headers={"Accept": "application/json",
                 **({"Authorization": f"Bearer {get_settings().insee_token}"} if get_settings().insee_token else {})},
    )
    if resp.status_code == 200 and "json" in resp.headers.get("content-type", ""):
        data = resp.json()
        total = data.get("header", {}).get("total", "?")
        items.append(RawItem(
            source_id=spec.id,
            title=f"INSEE Sirene v3 — unités légales actives NAF 70.22 (conseil informatique) : {total}",
            url="https://portail-api.insee.fr/api/sirene/v3/unites_legales",
            text=f"Nombre total d'unités légales actives (NAF 70.22) : {total}. "
                 f"Source : API Sirene v3 INSEE, consultée le jour du cycle.",
            meta={"total": total},
        ))
    else:
        # Repli Melodi (données macro) si Sirene indisponible
        resp2 = client.get(
            "https://portail-api.insee.fr/melodi/json/bdseries/SERIES_BDF",
            params={"indicateur": "ICAM"})
        if resp2.status_code == 200:
            items.append(RawItem(
                source_id=spec.id, title="INSEE Melodi — indicateur macro (repli)",
                url="https://portail-api.insee.fr/melodi", text=resp2.text[:3000]))
    return items
