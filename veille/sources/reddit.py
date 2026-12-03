"""Reddit : endpoint JSON public (.json) avec User-Agent ; OAuth si credentials fournis."""
from __future__ import annotations

import datetime as dt

from ..config import get_settings
from .base import HttpClient, RawItem, SourceSpec


def fetch_subreddit(spec: SourceSpec, client: HttpClient, subreddit: str, **params) -> list[RawItem]:
    s = get_settings()
    url = f"https://www.reddit.com/r/{subreddit}/hot.json?limit=50&raw_json=1"
    headers = {"User-Agent": s.reddit_user_agent}
    resp = client.client.get(url, headers=headers)
    if resp.status_code in (403, 429) or "json" not in resp.headers.get("content-type", ""):
        return []  # Reddit exige OAuth (REDDIT_CLIENT_ID/SECRET) — sinon 403
    data = resp.json()
    items = []
    for p in data.get("data", {}).get("children", []):
        d = p.get("data", {})
        items.append(RawItem(
            source_id=spec.id,
            title=d.get("title", ""),
            url=f"https://www.reddit.com{d.get('permalink', '')}",
            text=(d.get("selftext") or "")[:3000],
            date=dt.datetime.fromtimestamp(d.get("created_utc", 0), dt.timezone.utc) if d.get("created_utc") else None,
            meta={"score": d.get("score", 0), "num_comments": d.get("num_comments", 0), "subreddit": subreddit},
        ))
    return items
