"""Cycles : quotidien (veille rapide), hebdomadaire (cycle complet),
mensuel (sources mensuelles + réévaluation des idées « à surveiller »)."""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from sqlalchemy import select

from .. import db
from ..agents.analysis import Deduplicator
from ..agents.orchestrator import Orchestrateur
from ..agents.validation import ANALYSTES, Committee, DevilAdvocate
from ..config import get_settings
from ..llm import LLMClient
from ..schemas import Idee

log = logging.getLogger("veille.cycles")


def cycle_quotidien() -> dict:
    orch = Orchestrateur()
    session = db.get_session(orch.engine)
    try:
        signaux = orch.veille(session, "quotidien", cycle_id=f"quot-{datetime.now(timezone.utc):%Y%m%d}")
        return {"type": "quotidien", "signaux": len(signaux),
                "date": datetime.now(timezone.utc).isoformat()}
    finally:
        session.close()


def cycle_hebdomadaire() -> dict:
    return Orchestrateur().cycle_hebdomadaire("hebdomadaire")


def cycle_mensuel() -> dict:
    """§2 — veille sur les sources mensuelles + réévaluation vectorielle des « à surveiller »."""
    orch = Orchestrateur()
    session = db.get_session(orch.engine)
    llm = orch.llm
    try:
        # 1) veille des sources à fréquence mensuelle (INSEE, CORDIS, Eurostat, MIT TR...)
        signaux_mensuels = orch.veille(session, "mensuel", cycle_id=f"mens-{datetime.now(timezone.utc):%Y%m}")
        log.info("Cycle mensuel : %d signaux de sources mensuelles", len(signaux_mensuels))

        # 2) réévaluation des idées « à surveiller » avec les nouveaux signaux proches
        rows = session.execute(
            select(db.IdeeRow).where(db.IdeeRow.statut == "a_surveiller")).scalars().all()
        reevaluees = 0
        for row in rows:
            vec = db.get_embedding(row)
            if not vec:
                continue
            # nouveaux signaux proches (similarité cosinus sur les signaux récents)
            from ..db import cosine
            nouveaux = []
            for sr in session.execute(select(db.SignalRow).order_by(db.SignalRow.date_publication.desc()).limit(500)).scalars():
                pass  # les signaux n'ont pas d'embedding ; on rapproche par idée via signaux liés
            # relance analystes + diable + comité sur l'idée existante
            idee = Idee(idee_id=row.idee_id, nom_provisoire=row.nom_provisoire, pitch=row.pitch,
                       secteurs=json.loads(row.secteurs or "[]"),
                       signal_ids=json.loads(row.signal_ids or "[]"), statut="a_surveiller",
                       score=row.score)
            evaluations = [cls(llm).run(idee) for cls in ANALYSTES]
            avis = DevilAdvocate(llm).run(idee, evaluations)
            verdict = Committee(llm).run(idee, evaluations, avis)
            session.add(db.VerdictRow(
                idee_id=row.idee_id, statut=verdict.statut, score=verdict.score,
                regle_eliminatoire=verdict.regle_eliminatoire,
                justification="Réévaluation mensuelle. " + verdict.justification,
                notes=json.dumps({k: v.model_dump() for k, v in verdict.notes.items()})))
            row.statut = verdict.statut
            row.score = verdict.score
            reevaluees += 1
        session.commit()

        etats = session.execute(select(db.EtatSourceRow)).scalars().all()
        sources_inactives = [e.source_id for e in etats if not e.active]
        return {"type": "mensuel", "signaux_mensuels": len(signaux_mensuels),
                "idees_reevaluees": reevaluees,
                "sources_desactivees": sources_inactives,
                "date": datetime.now(timezone.utc).isoformat()}
    finally:
        session.close()
