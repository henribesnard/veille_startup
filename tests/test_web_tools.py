"""§1.2 — recherche_web passe par l'API Conversations avec l'outil web_search,
incrémente usage.appels_web_search ; les sources web_search produisent des items."""
import json
from types import SimpleNamespace

from veille.agents import tools
from veille.llm import Usage
from veille.sources.base import SourceSpec
from veille.sources.registry import run_source
from veille.sources.base import HttpClient


def _fake_conversations(monkeypatch, captured):
    from mistralai.client import Mistral

    class FakeConversations:
        def start(self, **kw):
            captured.update(kw)
            return SimpleNamespace(outputs=[SimpleNamespace(content=[
                SimpleNamespace(type="tool_reference", title="T", url="https://exemple.fr/a",
                                description="extrait"),
            ])])

    def fake_init(self, **kw):
        self.beta = SimpleNamespace(conversations=FakeConversations())
    monkeypatch.setattr(Mistral, "__init__", fake_init)


def test_recherche_web_compte_et_url(monkeypatch):
    captured = {}
    _fake_conversations(monkeypatch, captured)
    u = Usage()
    tools.lier_usage(u)
    out = json.loads(tools.recherche_web("Bpifrance i-Nov 2026"))
    assert out[0]["url"] == "https://exemple.fr/a"
    assert captured["tools"] == [{"type": "web_search"}]
    assert u.appels_web_search == 1
    tools.lier_usage(None)


def test_recherche_web_premium(monkeypatch):
    captured = {}
    _fake_conversations(monkeypatch, captured)
    tools.recherche_web("actu", premium=True)
    assert captured["tools"] == [{"type": "web_search_premium"}]


def test_source_web_search_produit_items(monkeypatch):
    captured = {}
    _fake_conversations(monkeypatch, captured)
    tools.lier_usage(Usage())
    spec = SourceSpec(id="yc_rfs", nom="YC RFS", methode="web_search",
                      url="https://www.ycombinator.com/rfs", frequence="hebdomadaire",
                      agent="veilleur_startups")
    items = run_source(spec, HttpClient())
    assert len(items) == 1 and items[0].url == "https://exemple.fr/a"
    tools.lier_usage(None)
