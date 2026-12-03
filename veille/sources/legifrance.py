"""§2 — Légifrance via l'API officielle PISTE (OAuth client credentials, secrets
PISTE_CLIENT_ID / PISTE_CLIENT_SECRET). Sans credentials : flux RSS officiel du JORF.
Plus de page HTML lue comme du JSON."""
from __future__ import annotations

import datetime as dt

from ..config import get_settings
from .base import HttpClient, RawItem, SourceSpec
from .rss import fetch_rss

_PISTE_TOKEN_URL = "https://oauth.piste.gouv.fr/api/oauth/token"
_PISTE_API = "https://api.piste.gouv.fr"


def _piste_token(client: HttpClient) -> str | None:
    s = get_settings()
    if not (s.piste_client_id and s.piste_client_secret):
        return None
    resp = client.post(_PISTE_TOKEN_URL, json_body={
        "grant_type": "client_credentials",
        "client_id": s.piste_client_id,
        "client_secret": s.piste_client_secret,
        "scope": "openid",
    })
    if resp.status_code != 200:
        return None
    return resp.json().get("access_token")


def fetch_jorf(spec: SourceSpec, client: HttpClient, **params) -> list[RawItem]:
    token = _piste_token(client)
    if token:
        today = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
        resp = client.client.get(
            f"{_PISTE_API}/jorf/jo",
            headers={"Authorization": f"Bearer {token}"},
            params={"date": today},
        )
        if resp.status_code == 200:
            items = []
            data = resp.json()
            articles = data if isinstance(data, list) else data.get("articles", data.get("textes", []))
            for art in articles[:50]:
                items.append(RawItem(
                    source_id=spec.id,
                    title=art.get("titre", art.get("title", "")),
                    url=f"https://www.legifrance.gouv.fr/jorf/id/{art.get('id', '')}",
                    text=str(art.get("texte", art.get("contenu", "")))[:3000],
                    date=dt.datetime.now(dt.timezone.utc),
                ))
            if items:
                return items
    # Repli : flux RSS officiel du JORF
    spec_rss = SourceSpec(id=spec.id, nom=spec.nom + " (RSS JORF)", methode="rss",
                          url="https://www.legifrance.gouv.fr/rss/jorf",
                          frequence=spec.frequence, agent=spec.agent)
    return fetch_rss(spec_rss, client)
