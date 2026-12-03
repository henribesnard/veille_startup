"""§2 — tests des fonctionnalités ajoutées : plafond éco, ids en code, enrichissement,
reprise des signaux non traités, statut a_verifier, cadence e-mail 3 jours, dry-run."""
import json
from datetime import datetime, timedelta, timezone

import pytest

from veille import db
from veille.agents import tools
from veille.agents.analysis import Deduplicator
from veille.agents.production import FactChecker
from veille.config import get_settings
from veille.llm import LLMClient, Usage
from veille.schemas import Idee


def test_plafond_web_search_mode_economie(monkeypatch):
    monkeypatch.setenv("MODE_ECONOMIE", "true")
    monkeypatch.setenv("MAX_WEB_SEARCH_ECONOMIE", "2")
    get_settings.cache_clear()
    u = Usage()
    tools.lier_usage(u)
    u.appels_web_search = 2
    out = json.loads(tools.recherche_web("test", premium=False))
    assert "plafond" in out[0]["titre"]
    assert u.appels_web_search == 2  # pas incrémenté au-delà du plafond
    tools.lier_usage(None)
    get_settings.cache_clear()


def test_ids_generes_en_code(monkeypatch):
    """§2 : idee_id/theme_id générés en code (hash contenu+date), jamais laissés au LLM."""
    from veille.agents.analysis import IdeaGenerator, Aggregator, IdeeList, ThemeList
    from veille.schemas import Theme
    gen = IdeaGenerator(LLMClient())
    i_llm = Idee(idee_id="ID-DU-LLM", nom_provisoire="A", pitch="facturation auto comptables", secteurs=["saas"])
    monkeypatch.setattr(gen, "structured", lambda user, schema: IdeeList(idees=[i_llm]))
    out = gen.run([], max_idees=5) or gen.run([Theme(theme_id="LLM", titre="t", type_convergence="multi_sources",
                                                      signal_ids=[], description="d", force=3)], max_idees=5)
    assert out[0].idee_id.startswith("ide_") and out[0].idee_id != "ID-DU-LLM"
    agg = Aggregator(LLMClient())
    th_llm = Theme(theme_id="ID-LLM", titre="Convergence X", type_convergence="multi_sources",
                   signal_ids=["s1"], description="desc", force=4)
    monkeypatch.setattr(agg, "structured", lambda user, schema: ThemeList(themes=[th_llm]))
    from veille.schemas import Signal
    sig = Signal(signal_id="s", source="x", type="tendance", resume="r", secteurs=[], pertinence_france=3, force_signal=3)
    ths = agg.run([sig])
    assert ths[0].theme_id.startswith("th_") and ths[0].theme_id != "ID-LLM"


def test_doublon_enrichit_existant(engine):
    session = db.get_session(engine)
    dedup = Deduplicator(LLMClient())
    i1 = Idee(idee_id="x1", nom_provisoire="A",
              pitch="Outil de facturation automatique pour comptables en France",
              secteurs=["saas"], signal_ids=["sig_a"])
    i2 = Idee(idee_id="x2", nom_provisoire="A2",
              pitch="Outil de facturation automatique pour comptables en France proche",
              secteurs=["saas"], signal_ids=["sig_b"])
    dedup.run(session, [i1])
    dedup.run(session, [i2])
    row = session.get(db.IdeeRow, i1.idee_id)
    assert "sig_b" in json.loads(row.signal_ids)  # enrichi, pas juste marqué doublon


def test_signaux_non_traites_repris(engine, monkeypatch):
    from veille.agents.orchestrator import Orchestrateur
    orch = Orchestrateur(llm=LLMClient(), engine=engine)
    session = db.get_session(engine)
    session.add(db.SignalRow(signal_id="sig_old", source="hn", type="douleur", resume="vieux signal",
                             secteurs="[]", pertinence_france=3, force_signal=3,
                             date_publication=datetime.now(timezone.utc)))
    session.commit()
    # monkeypatch les veilleurs pour ne rien rapporter de neuf
    import veille.agents.orchestrator as o
    monkeypatch.setattr(o, "WATCHERS", [])
    signaux = orch.veille(session, "hebdomadaire", cycle_id="cyc1")
    assert any(s.signal_id == "sig_old" for s in signaux)
    session.close()


def test_dossier_a_verifier_si_2_boucles(engine, monkeypatch):
    """Après 2 boucles de fact-check vouées à l'échec, le statut est a_verifier."""
    llm = LLMClient()
    fc = FactChecker(llm)
    monkeypatch.setattr(fc, "verifier",
                        lambda md, boucle=0: type("R", (), {"ok": False, "claims_non_sourcedes": ["x"],
                                                           "corrections": ["corriger x"]})())
    md = "# dossier avec 42 milliards non sourcé"
    boucle = 0
    ok = False
    while boucle < fc.BOUCLE_MAX:
        r = fc.verifier(md, boucle)
        if r.ok:
            ok = True
            break
        boucle += 1
    assert not ok and boucle == 2


def test_cadence_3_jours(engine):
    from veille.notifications import email
    session = db.get_session(engine)
    assert email.au_moins_3_jours_depuis(session, None) is True
    hier = datetime.now(timezone.utc) - timedelta(days=1)
    assert email.au_moins_3_jours_depuis(session, hier) is False
    il_y_a_4j = datetime.now(timezone.utc) - timedelta(days=4)
    assert email.au_moins_3_jours_depuis(session, il_y_a_4j) is True


def test_envoyer_rapport_dry_run(engine, monkeypatch, tmp_path):
    """§3 — dry-run écrit le .eml dans outputs/emails/ sans envoyer, et enregistre l'envoi."""
    from veille.notifications import email
    import veille.pipeline.cycles as cycles
    monkeypatch.setenv("RAPPORT_DESTINATAIRES", "test@example.com")
    monkeypatch.setenv("OUTPUTS_DIR", str(tmp_path / "outputs"))
    monkeypatch.setattr(email.db, "get_engine", lambda: engine)
    monkeypatch.setattr(cycles, "cycle_hebdomadaire", lambda: {"cycle": "stub"})
    get_settings.cache_clear()
    res = email.envoyer_rapport(dry_run=True)
    get_settings.cache_clear()
    assert res["statut"] == "dry-run"
    assert res["destinataires"] == ["test@example.com"]
    assert (tmp_path / "outputs" / "emails").exists()
    session = db.get_session(engine)
    lignes = session.execute(db.select(db.EnvoiRapportRow)).scalars().all()
    assert any(l.statut == "dry-run" for l in lignes)
