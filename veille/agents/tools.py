"""§1.2 — Outils web donnés aux agents (harnais SDK Agents : fonctions Python).

La recherche web hébergée s'appelle via l'API Conversations (client.beta.conversations)
avec l'outil intégré {"type": "web_search"} / {"type": "web_search_premium"} (AFP/AP).
Chaque appel est comptabilisé dans usage.appels_web_search.
"""
from __future__ import annotations

import json
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..llm import Usage


def _mistral_client():
    from mistralai.client import Mistral
    from ..config import ensure_mistral_key, get_settings
    ensure_mistral_key()
    return Mistral(api_key=get_settings().mistral_api_key)


def recherche_web(query: str, premium: bool = False, max_resultats: int = 8) -> str:
    """Recherche web (web_search_premium = + dépêches AFP/AP). Retourne du JSON : [{titre, url, extrait}]."""
    usage: "Usage | None" = _USAGE[0]
    from ..config import get_settings
    s = get_settings()
    if s.mode_economie and usage is not None and usage.appels_web_search >= s.max_web_search_economie:
        return json.dumps([{"titre": "plafond mode économie atteint", "url": "", "extrait": ""}], ensure_ascii=False)
    if usage is not None:
        usage.appels_web_search += 1
    tool = {"type": "web_search_premium" if premium else "web_search"}
    resp = _mistral_client().beta.conversations.start(
        model="mistral-small-latest",
        inputs=f"Recherche web : {query}\nDonne les {max_resultats} résultats les plus pertinents avec titre, URL et extrait (1 phrase).",
        tools=[tool],
    )
    resultats = []
    for entry in getattr(resp, "outputs", []) or []:
        for content in getattr(entry, "content", []) or []:
            if getattr(content, "type", "") == "tool_reference":
                resultats.append({
                    "titre": getattr(content, "title", "") or "",
                    "url": getattr(content, "url", "") or "",
                    "extrait": getattr(content, "description", "") or "",
                })
    if not resultats:
        texte = ""
        for entry in getattr(resp, "outputs", []) or []:
            for content in getattr(entry, "content", []) or []:
                if getattr(content, "type", "") == "text":
                    texte += getattr(content, "text", "") + "\n"
        resultats = [{"titre": query[:80], "url": "", "extrait": texte.strip()[:500]}]
    return json.dumps(resultats[:max_resultats], ensure_ascii=False, indent=2)


def lire_page(url: str, max_chars: int = 6000) -> str:
    """Ouvre une page citée (respecte robots.txt) pour le vérificateur fact-checker."""
    from ..sources.base import HttpClient
    client = HttpClient()
    resp = client.get(url, respect_robots=True)
    texte = resp.text
    import re
    texte = re.sub(r"<script.*?</script>|<style.*?</style>", " ", texte, flags=re.S | re.I)
    texte = re.sub(r"<[^>]+>", " ", texte)
    texte = re.sub(r"\s+", " ", texte)
    return texte[:max_chars]


_USAGE: list["Usage | None"] = [None]


def lier_usage(usage: "Usage") -> None:
    _USAGE[0] = usage


def _definir_outils_agents():
    """Définit les outils au niveau module (requis par @agents.tool) et les retourne."""
    from mistralai import agents

    global recherche_web_agent, recherche_web_premium_agent, lire_page_agent

    @agents.tool
    def recherche_web_agent(query: str) -> str:
        """Recherche web actuelle avec URLs des sources. À utiliser pour vérifier tout fait/chiffre."""
        return recherche_web(query)

    @agents.tool
    def recherche_web_premium_agent(query: str) -> str:
        """Recherche web premium (inclut les dépêches AFP/AP). Pour l'actualité vérifiée."""
        return recherche_web(query, premium=True)

    @agents.tool
    def lire_page_agent(url: str) -> str:
        """Ouvre une URL citée et retourne son texte (pour fact-checker une source)."""
        return lire_page(url)

    return [recherche_web_agent, recherche_web_premium_agent, lire_page_agent]


_OUTILS_AGENTS = None


def outils_web_pour_agents():
    global _OUTILS_AGENTS
    if _OUTILS_AGENTS is None:
        _OUTILS_AGENTS = _definir_outils_agents()
    return _OUTILS_AGENTS
