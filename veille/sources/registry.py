"""Exécution d'une source déclarée dans config/sources.yaml vers des RawItem."""
from __future__ import annotations

import importlib
import json

from .base import HttpClient, RawItem, SourceSpec


def run_source(spec: SourceSpec, client: HttpClient) -> list[RawItem]:
    if spec.methode == "web_search":
        # §1.2 : les sources web_search produisent des items via l'outil recherche_web
        from ..agents.tools import recherche_web
        from ..llm import LLMClient
        from .base import RawItem
        query = f"{spec.nom} — nouveautés, annonces, appels à projets en cours (France/UE) 2026"
        try:
            resultats = json.loads(recherche_web(query))
        except Exception as e:
            import logging
            logging.getLogger("veille.sources").error("Source web_search %s en échec: %s", spec.id, e)
            return []
        return [RawItem(source_id=spec.id, title=r.get("titre", ""), url=r.get("url", ""),
                        text=r.get("extrait", "")) for r in resultats[:10]]
    if not spec.fetch:
        # source RSS par défaut
        from .rss import fetch_rss
        return fetch_rss(spec, client, **(spec.params or {}))
    mod_name, fn_name = spec.fetch.rsplit(":", 1)
    fn = getattr(importlib.import_module(mod_name), fn_name)
    return fn(spec, client, **(spec.params or {}))
