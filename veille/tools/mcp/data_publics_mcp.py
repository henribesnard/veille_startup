"""MCP données publiques FR/UE : INSEE, data.gouv.fr, EUR-Lex, Légifrance/JORF, CORDIS, TED.
Lancement : python -m veille.tools.mcp.data_publics_mcp"""
from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from _common import HttpClient, items_json, make_spec
from veille.sources import cordis, datagouv, eurlex, insee, legifrance, ted

mcp = FastMCP("veille-data-publics")


@mcp.tool()
def jorf_du_jour() -> str:
    """Textes publiés au JORF aujourd'hui (lois, décrets, arrêtés)."""
    spec = make_spec("jorf", "JORF", "https://www.legifrance.gouv.fr/jorf/jo")
    return items_json(legifrance.fetch_jorf(spec, HttpClient()))


@mcp.tool()
def eurlex_recents() -> str:
    """Actes récents du Journal officiel de l'UE."""
    spec = make_spec("eurlex", "EUR-Lex", "https://eur-lex.europa.eu/legal-content/FR/TXT/?uri=OJ:RECENT")
    return items_json(eurlex.fetch_recent(spec, HttpClient()))


@mcp.tool()
def datagouv_nouveaux(limit: int = 20) -> str:
    """Jeux de données récemment publiés sur data.gouv.fr."""
    spec = make_spec("datagouv", "data.gouv.fr", "https://www.data.gouv.fr/api/1/datasets/")
    return items_json(datagouv.fetch(spec, HttpClient())[:limit])


@mcp.tool()
def insee_conjoncture() -> str:
    """Indicateurs de conjoncture INSEE (démographie, emploi)."""
    spec = make_spec("insee", "INSEE", "https://api.insee.fr/api/v1")
    return items_json(insee.fetch(spec, HttpClient()))


@mcp.tool()
def cordis_projets(limit: int = 20) -> str:
    """Projets européens récemment financés (CORDIS)."""
    spec = make_spec("cordis", "CORDIS", "https://cordis.europa.eu/api/projects")
    return items_json(cordis.fetch(spec, HttpClient())[:limit])


@mcp.tool()
def ted_marches(limit: int = 20) -> str:
    """Avis de marché publics européens récents (TED)."""
    spec = make_spec("ted", "TED", "https://ted.europa.eu/api/notices")
    return items_json(ted.fetch(spec, HttpClient())[:limit])


if __name__ == "__main__":
    mcp.run()
