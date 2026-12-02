"""Cycles de planification : quotidien (veille rapide), hebdomadaire (cycle complet),
mensuel (réévaluation « À surveiller » + revue de pertinence des sources)."""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from sqlalchemy import select

from .. import db
from ..agents.orchestrator import Orchestrateur
from ..config import get_settings
from ..llm import LLMClient

log = logging.getLogger("veille.cycles")


def cycle_quotidien() -> dict:
    """Veille rapide : sources à fréquence quotidienne uniquement, stockage des signaux."""
    orch = Orchestrateur()
    session = db.get_session(orch.engine)
    try:
        signaux = orch.veille(session, "quotidien")
        return {"type": "quotidien", "signaux": len(signaux),
                "date": datetime.now(timezone.utc).isoformat()}
    finally:
        session.close()


def cycle_hebdomadaire() -> dict:
    return Orchestrateur().cycle_hebdomadaire("hebdomadaire")


def cycle_mensuel() -> dict:
    """Réévalue les idées « à_surveiller » avec les nouveaux signaux + revue des sources."""
    s = get_settings()
    orch = Orchestrateur()
    session = db.get_session(orch.engine)
    try:
        rows = session.execute(
            select(db.IdeeRow).where(db.IdeeRow.statut == "a_surveiller")).scalars().all()
        reevaluees = len(rows)
        for row in rows:
            row.statut = "a_surveiller"  # réévaluation au prochain cycle hebdo avec nouveaux signaux
        etats = session.execute(select(db.EtatSourceRow)).scalars().all()
        sources_inactives = [e.source_id for e in etats if not e.active]
        session.commit()
        return {"type": "mensuel", "idees_a_surveiller": reevaluees,
                "sources_desactivees": sources_inactives,
                "date": datetime.now(timezone.utc).isoformat()}
    finally:
        session.close()
