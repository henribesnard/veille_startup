"""§1.1 — chaque chemin de code LLM (agents, chat, embed) doit s'importer et tourner
SANS le mode stub, avec les appels réseau simulés (respx-like via monkeypatch)."""
import json
from types import SimpleNamespace

import pytest

from veille.llm import LLMClient, Usage
from veille import schemas


class FakeCompletions:
    def create(self, **kw):
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(
                content=json.dumps({"signal_id": "s1", "source": "x",
                                     "date_publication": "2026-01-01T00:00:00+00:00",
                                     "type": "tendance", "resume": "r", "secteurs": [],
                                     "pertinence_france": 3, "force_signal": 3})))],
            usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5))


class FakeEmbeddings:
    def create(self, **kw):
        return SimpleNamespace(data=[SimpleNamespace(embedding=[0.1] * 8)])


def _fake_client(monkeypatch):
    from mistralai.client import Mistral
    monkeypatch.setattr(Mistral, "__init__", lambda self, **kw: None)
    monkeypatch.setattr(Mistral, "chat", property(lambda self: SimpleNamespace(complete=FakeCompletions().create)))
    monkeypatch.setattr(Mistral, "embeddings", property(lambda self: FakeEmbeddings()))


def test_chat_path_sans_stub(monkeypatch):
    monkeypatch.setenv("VEILLE_LLM_MODE", "chat")
    from veille.config import get_settings
    get_settings.cache_clear()
    _fake_client(monkeypatch)
    llm = LLMClient()
    out = llm.complete_structured("sys", "user", schemas.Signal)
    assert out.signal_id == "s1"
    assert llm.usage.tokens_entree == 10
    get_settings.cache_clear()


def test_embed_path_sans_stub(monkeypatch):
    monkeypatch.setenv("VEILLE_LLM_MODE", "chat")
    from veille.config import get_settings
    get_settings.cache_clear()
    _fake_client(monkeypatch)
    llm = LLMClient()
    vec = llm.embed(["texte"])[0]
    assert len(vec) == 8
    get_settings.cache_clear()


def test_agents_path_sans_stub(monkeypatch):
    """Le chemin agents.Agent doit exister et appeler run() (mocké)."""
    monkeypatch.setenv("VEILLE_LLM_MODE", "agents")
    from veille.config import get_settings
    get_settings.cache_clear()
    from mistralai import agents

    class FakeResult:
        text = json.dumps({"signal_id": "s2", "source": "x",
                           "date_publication": "2026-01-01T00:00:00+00:00",
                           "type": "douleur", "resume": "r", "secteurs": [],
                           "pertinence_france": 4, "force_signal": 4})

    class FakeAgent:
        def __init__(self, **kw):
            self.kw = kw
        async def run(self, user):
            return FakeResult()

    monkeypatch.setattr(agents, "Agent", FakeAgent)
    llm = LLMClient()
    out = llm.complete_structured("sys", "user", schemas.Signal)
    assert out.signal_id == "s2"
    get_settings.cache_clear()
