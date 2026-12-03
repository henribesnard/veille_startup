"""GitHub API officielle (token optionnel pour relever les limites de débit)."""
from __future__ import annotations

import datetime as dt

from ..config import get_settings
from .base import HttpClient, RawItem, SourceSpec


def _headers() -> dict:
    s = get_settings()
    return {"Authorization": f"Bearer {s.github_token}"} if s.github_token else {}


def fetch_trending(spec: SourceSpec, client: HttpClient, **params) -> list[RawItem]:
    import datetime as _dt
    date_ref = (_dt.datetime.now(_dt.timezone.utc) - _dt.timedelta(days=7)).strftime("%Y-%m-%d")
    resp = client.client.get(spec.url, headers=_headers(),
                             params={"q": f"created:>{date_ref} sort:stars", "per_page": 30})
    items = []
    for r in resp.json().get("items", [])[:30]:
        items.append(RawItem(
            source_id=spec.id, title=r.get("full_name", ""), url=r.get("html_url", ""),
            text=(r.get("description") or "")[:2000],
            date=dt.datetime.fromisoformat(r["created_at"].replace("Z", "+00:00")) if r.get("created_at") else None,
            meta={"stars": r.get("stargazers_count", 0), "language": r.get("language")},
        ))
    return items


def fetch_hot_issues(spec: SourceSpec, client: HttpClient, **params) -> list[RawItem]:
    q = "type:issue state:open sort:reactions-desc reactions:>20"
    resp = client.client.get(
        "https://api.github.com/search/issues",
        headers=_headers(), params={"q": q, "per_page": 30})
    items = []
    for it in resp.json().get("items", [])[:30]:
        items.append(RawItem(
            source_id=spec.id, title=it.get("title", ""), url=it.get("html_url", ""),
            text=(it.get("body") or "")[:2000],
            date=dt.datetime.fromisoformat(it["created_at"].replace("Z", "+00:00")) if it.get("created_at") else None,
            meta={"reactions": it.get("reactions", {}).get("total_count", 0), "repo": it.get("repository_url", "")},
        ))
    return items
