"""MCP Hacker News : top stories / Ask HN / Show HN du moment.
Lancement : python -m veille.tools.mcp.hn_mcp  (stdio)"""
from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from _common import HttpClient, items_json, make_spec
from veille.sources import hn

mcp = FastMCP("veille-hn")


@mcp.tool()
def hn_ask(limit: int = 20) -> str:
    """Derniers posts Ask HN (besoins exprimés) avec score et commentaires."""
    client = HttpClient()
    spec = make_spec("hn_ask", "HN Ask HN", "https://hacker-news.firebaseio.com/v0/askstories.json")
    return items_json(hn.fetch_ask(spec, client)[:limit])


@mcp.tool()
def hn_show(limit: int = 20) -> str:
    """Derniers posts Show HN (lancements)."""
    client = HttpClient()
    spec = make_spec("hn_show", "HN Show HN", "https://hacker-news.firebaseio.com/v0/showstories.json")
    return items_json(hn.fetch_show(spec, client)[:limit])


if __name__ == "__main__":
    mcp.run()
