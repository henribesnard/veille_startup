"""arXiv API officielle. On cible les catégories cs.AI, cs.LG, cs.HC, cs.CY, q-bio."""
from __future__ import annotations

import datetime as dt
import xml.etree.ElementTree as ET

from .base import HttpClient, RawItem, SourceSpec

NS = {"a": "http://www.w3.org/2005/Atom"}


def fetch(spec: SourceSpec, client: HttpClient, **params) -> list[RawItem]:
    resp = client.get(spec.url)
    root = ET.fromstring(resp.content)
    items = []
    for e in root.findall("a:entry", NS):
        title = (e.findtext("a:title", default="", namespaces=NS) or "").strip().replace("\n", " ")
        summary = (e.findtext("a:summary", default="", namespaces=NS) or "").strip()
        link = e.findtext("a:id", default="", namespaces=NS)
        pub = e.findtext("a:published", default="", namespaces=NS)
        items.append(RawItem(
            source_id=spec.id, title=title, url=link, text=summary[:4000],
            date=dt.datetime.fromisoformat(pub.replace("Z", "+00:00")) if pub else None,
            meta={"abs": summary},
        ))
    return items
