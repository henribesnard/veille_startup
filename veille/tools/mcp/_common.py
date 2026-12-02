"""Utilitaires communs aux serveurs MCP : client HTTP local réutilisant veille.sources."""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

from veille.sources.base import HttpClient, RawItem, SourceSpec  # noqa: E402


def item_to_dict(it: RawItem) -> dict:
    return {
        "source_id": it.source_id, "title": it.title, "url": it.url,
        "text": it.text[:1500],
        "date": it.date.isoformat() if it.date else None,
        "meta": it.meta,
    }


def items_json(items: list[RawItem]) -> str:
    return json.dumps([item_to_dict(i) for i in items], ensure_ascii=False, indent=2)


def make_spec(sid: str, nom: str, url: str, methode: str = "api") -> SourceSpec:
    return SourceSpec(id=sid, nom=nom, methode=methode, url=url, frequence="quotidien", agent="mcp")
