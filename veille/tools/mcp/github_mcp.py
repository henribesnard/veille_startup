"""MCP GitHub + Product Hunt + flux RSS générique.
Lancement : python -m veille.tools.mcp.github_mcp"""
from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from _common import HttpClient, items_json, make_spec
from veille.sources import github, producthunt, rss

mcp = FastMCP("veille-github-rss")


@mcp.tool()
def github_trending(days: int = 7, per_page: int = 20) -> str:
    """Dépôts GitHub créés dans les derniers jours, triés par stars."""
    spec = make_spec("github_trending", "GitHub trending",
                     f"https://api.github.com/search/repositories?q=created:>{days}days+sort:stars&per_page={per_page}")
    return items_json(github.fetch_trending(spec, HttpClient()))


@mcp.tool()
def github_hot_issues(min_reactions: int = 50, per_page: int = 20) -> str:
    """Issues GitHub ouvertes avec le plus de réactions."""
    spec = make_spec("github_issues", "GitHub hot issues", "https://api.github.com/search/issues")
    return items_json(github.fetch_hot_issues(spec, HttpClient(), q=f"reactions:>{min_reactions}", per_page=per_page))


@mcp.tool()
def producthunt_today(limit: int = 20) -> str:
    """Lancements Product Hunt du jour (nécessite PRODUCTHUNT_TOKEN)."""
    spec = make_spec("producthunt", "Product Hunt", "https://api.producthunt.com/v2/api/graphql")
    return items_json(producthunt.fetch(spec, HttpClient())[:limit])


@mcp.tool()
def rss_feed(url: str, limit: int = 30) -> str:
    """Flux RSS quelconque (respecte le flux officiel, pas de scraping)."""
    spec = make_spec("rss_" + url[:30], "RSS", url, methode="rss")
    return items_json(rss.fetch_rss(spec, HttpClient())[:limit])


if __name__ == "__main__":
    mcp.run()
