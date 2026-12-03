"""§1.4 — le rédacteur reçoit la matière complète et DossierRow.sources contient les vraies URL."""
import json
import re

from veille.agents.production import DossierWriter
from veille.llm import LLMClient
from veille.schemas import Idee, Verdict


def test_writer_transmet_contexte(monkeypatch):
    captured = {}
    llm = LLMClient()
    def fake_text(sys, user, model=None):
        captured["user"] = user
        return "# dossier\nhttp://x.fr https://y.fr/page 12 milliards €"
    monkeypatch.setattr(llm, "complete_text", fake_text)
    idee = Idee(idee_id="ide_1", nom_provisoire="X", pitch="p", secteurs=["saas"],
                signal_ids=["sig_1"])
    verdict = Verdict(idee_id="ide_1", statut="retenue", score=4.0, justification="ok")
    contexte = json.dumps({"theme": {"titre": "T"}, "signaux_sources": [{"url": "https://src.fr"}],
                           "evaluations": [{"analyste": "marche"}], "avis_contra": {}})
    md = DossierWriter(llm).run(idee, verdict, contexte)
    assert "signaux_sources" in captured["user"] and "avis_contra" in captured["user"]
    urls = set(re.findall(r"https?://[^\s)\]]+", md))
    assert "https://y.fr/page" in urls
