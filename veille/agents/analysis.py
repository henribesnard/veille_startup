"""Niveau 2 — Analyse : agrégateur de motifs, générateur d'idées, dédoublonneur (vectoriel)."""
from __future__ import annotations

import hashlib
import json

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import db
from ..llm import LLMClient
from ..schemas import Idee, Signal, Theme
from .base import AgentBase


class ThemeList(BaseModel):
    themes: list[Theme]


class IdeeList(BaseModel):
    idees: list[Idee]


class Aggregator(AgentBase):
    name = "Agrégateur / Détecteur de motifs"
    prompt_file = "08_agregateur.md"

    def run(self, signaux: list[Signal]) -> list[Theme]:
        if not signaux:
            return []
        user = ("Signaux du cycle (JSON) :\n"
                + json.dumps([s.model_dump(mode="json") for s in signaux[:200]],
                             ensure_ascii=False))
        return self.structured(user, ThemeList).themes


class IdeaGenerator(AgentBase):
    name = "Générateur d'idées"
    prompt_file = "09_generateur_idees.md"

    def run(self, themes: list[Theme], max_idees: int = 30) -> list[Idee]:
        if not themes:
            return []
        user = ("Thèmes détectés (JSON). Génère 1 à 3 idées par thème, max %d au total :\n" % max_idees
                + json.dumps([t.model_dump(mode="json") for t in themes], ensure_ascii=False))
        idees = self.structured(user, IdeeList).idees[:max_idees]
        for i in idees:
            if not i.idee_id:
                i.idee_id = "ide_" + hashlib.md5(i.pitch.encode()).hexdigest()[:12]
        return idees


class Deduplicator(AgentBase):
    name = "Dédoublonneur / Mémoire"
    prompt_file = "10_dedoublonneur.md"

    SEUIL = 0.85

    def embed_idee(self, idee: Idee) -> list[float]:
        return self.llm.embed([f"{idee.nom_provisoire} {idee.pitch} {' '.join(idee.secteurs)}"])[0]

    def run(self, session: Session, idees: list[Idee]) -> list[Idee]:
        """Compare chaque idée à la base (pgvector/SQLite), marque doublons, stocke les nouvelles."""
        retenues: list[Idee] = []
        for idee in idees:
            vec = self.embed_idee(idee)
            similaires = db.trouver_similaires(session, vec, seuil=self.SEUIL)
            if similaires:
                idee.statut = "doublon"
                idee.doublon_de = similaires[0][0]
            else:
                idee.statut = "generee"
                row = db.IdeeRow(
                    idee_id=idee.idee_id, nom_provisoire=idee.nom_provisoire, pitch=idee.pitch,
                    theme_id=idee.theme_id,
                    signal_ids=json.dumps(idee.signal_ids), secteurs=json.dumps(idee.secteurs),
                    technique_generation=idee.technique_generation, statut=idee.statut,
                )
                db.set_embedding(row, vec)
                session.add(row)
                retenues.append(idee)
        session.commit()
        return retenues
