"""Mémoire 100 % Studio : fonctionne sans DATABASE_URL, via la document_library mockée."""
import json
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest


class FakeDocs:
    def __init__(self, store):
        self.store = store
    def upload(self, library_id, file):
        self.store[file.file_name] = json.loads(file.content.decode())
    def list(self, library_id):
        return [SimpleNamespace(id=n) for n in self.store]
    def text_content(self, library_id, document_id):
        return json.dumps(self.store[document_id])


class FakeLibraries:
    def __init__(self, store):
        self.store = store
        self.documents = FakeDocs(store)
    def list(self):
        return [SimpleNamespace(id="lib1", name="veille-startup-memoire")]
    def create(self, name, description=""):
        return SimpleNamespace(id="lib1")


def _patch_client(monkeypatch, store):
    from mistralai.client import Mistral
    def fake_init(self, **kw):
        self.beta = SimpleNamespace(libraries=FakeLibraries(store))
        self.embeddings = SimpleNamespace(create=lambda model, inputs: SimpleNamespace(
            data=[SimpleNamespace(embedding=[float(len(w)) for w in t.split()] + [0.0] * 8) for t in inputs]))
    monkeypatch.setattr(Mistral, "__init__", fake_init)


def test_memoire_studio_sans_database_url(monkeypatch):
    store = {}
    _patch_client(monkeypatch, store)
    monkeypatch.setenv("DATABASE_URL", "studio")
    from veille.config import get_settings
    get_settings.cache_clear()
    from veille import db
    from veille.studio_memory import StudioMemory
    from veille.schemas import Idee, Signal
    mem = StudioMemory()
    sig = Signal(signal_id="s1", source="hn", type="douleur", resume="r", secteurs=[], pertinence_france=3, force_signal=3)
    mem.add_signal(sig)
    assert mem.signaux_non_traites()[0]["signal_id"] == "s1"
    mem.marquer_traites("c1", ["s1"])
    assert mem.signaux_non_traites() == []
    i1 = Idee(idee_id="i1", nom_provisoire="A", pitch="outil facturation comptables", secteurs=["saas"])
    mem.add_idee(i1)
    sims = mem.idees_similaires("outil facturation comptables", seuil=0.5)
    assert sims and sims[0][0] == "i1"
    assert db.use_studio_memory() is True
    get_settings.cache_clear()


def test_cadence_envoi_en_memoire_studio(monkeypatch):
    store = {}
    _patch_client(monkeypatch, store)
    monkeypatch.setenv("DATABASE_URL", "studio")
    from veille.config import get_settings
    get_settings.cache_clear()
    from veille.studio_memory import StudioMemory
    mem = StudioMemory()
    assert mem.dernier_envoi_reussi() is None
    mem.add_envoi("envoye", "[Veille startups] Rapport")
    assert mem.dernier_envoi_reussi() is not None
    get_settings.cache_clear()
