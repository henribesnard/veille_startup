"""Exécution d'une source déclarée dans config/sources.yaml vers des RawItem."""
from __future__ import annotations

import importlib

from .base import HttpClient, RawItem, SourceSpec


def run_source(spec: SourceSpec, client: HttpClient) -> list[RawItem]:
    if spec.methode == "web_search":
        return []  # géré par les veilleurs via le connecteur web_search / web_search_premium
    if not spec.fetch:
        # source RSS par défaut
        from .rss import fetch_rss
        return fetch_rss(spec, client, **(spec.params or {}))
    mod_name, fn_name = spec.fetch.rsplit(":", 1)
    fn = getattr(importlib.import_module(mod_name), fn_name)
    return fn(spec, client, **(spec.params or {}))
