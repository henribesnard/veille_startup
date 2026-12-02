"""EUR-Lex : actes récents via l'API CELLAR (SPARQL simplifié) ou flux RSS des JOUE."""
from __future__ import annotations

import datetime as dt

from .base import HttpClient, RawItem, SourceSpec
from .rss import fetch_rss


def fetch_recent(spec: SourceSpec, client: HttpClient, **params) -> list[RawItem]:
    # Flux RSS du Journal officiel de l'UE (méthode fiable et officielle)
    spec_rss = SourceSpec(id=spec.id, nom=spec.nom, methode="rss",
                          url="https://eur-lex.europa.eu/legal-content/FR/TXT/?uri=OJ:RECENT",
                          frequence=spec.frequence, agent=spec.agent)
    items = fetch_rss(spec_rss, client)
    for it in items:
        it.date = it.date or dt.datetime.now(dt.timezone.utc)
    return items
