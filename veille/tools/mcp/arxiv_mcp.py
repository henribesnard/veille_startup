"""MCP Recherche : arXiv, OpenAlex, Semantic Scholar, HAL.
Lancement : python -m veille.tools.mcp.arxiv_mcp"""
from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from _common import HttpClient, items_json, make_spec
from veille.sources import arxiv, hal, openalex, semantic_scholar

mcp = FastMCP("veille-recherche")


@mcp.tool()
def arxiv_recent(categorie: str = "cs.AI", max_results: int = 20) -> str:
    """Derniers papiers arXiv d'une catégorie (ex: cs.AI, cs.LG, q-bio)."""
    spec = make_spec("arxiv", "arXiv", "http://export.arxiv.org/api/query",
                     )
    spec.url = (f"http://export.arxiv.org/api/query?search_query=cat:{categorie}"
                f"&sortBy=submittedDate&max_results={max_results}")
    return items_json(arxiv.fetch(spec, HttpClient()))


@mcp.tool()
def openalex_recent(query: str = "limitations future work", per_page: int = 20) -> str:
    """Papers OpenAlex récents correspondant à une requête."""
    spec = make_spec("openalex", "OpenAlex",
                     "https://api.openalex.org/works?per-page=%d" % per_page)
    spec.url = ("https://api.openalex.org/works?filter=default.search:" + query.replace(" ", "%20")
                + "&per-page=%d&sort=publication_date:desc" % per_page)
    return items_json(openalex.fetch(spec, HttpClient()))


@mcp.tool()
def semantic_scholar_search(query: str, limit: int = 20) -> str:
    """Recherche Semantic Scholar."""
    spec = make_spec("s2", "Semantic Scholar",
                     "https://api.semanticscholar.org/graph/v1/paper/search")
    spec.url = ("https://api.semanticscholar.org/graph/v1/paper/search?query="
                + query.replace(" ", "+") + f"&fields=title,abstract,year,citationCount&limit={limit}")
    return items_json(semantic_scholar.fetch(spec, HttpClient()))


@mcp.tool()
def hal_recent(rows: int = 20) -> str:
    """Derniers dépôts HAL (France)."""
    spec = make_spec("hal", "HAL",
                     f"https://api.archives-ouvertes.fr/search/?q=*:*&fl=title_s,abstract_s,submittedDate_s,uri_s&rows={rows}&sort=submittedDate_s desc")
    return items_json(hal.fetch(spec, HttpClient()))


if __name__ == "__main__":
    mcp.run()
