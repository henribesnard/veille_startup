"""Persistance : PostgreSQL + pgvector (prod) ou SQLite (v1, similarité cosinus en Python).
Tables : signaux, themes, idees (+embedding), evaluations, avis_contra, verdicts,
dossiers, decisions_comite (journal), couts_cycle, etat_sources (revue mensuelle)."""
from __future__ import annotations

import json
import math
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Float, Integer, String, Text, create_engine, select
from sqlalchemy.orm import Session, declarative_base

from .config import get_settings

Base = declarative_base()
IS_PG = False


class SignalRow(Base):
    __tablename__ = "signaux"
    signal_id = Column(String, primary_key=True)
    source = Column(String, index=True)
    url = Column(Text, default="")
    date_publication = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    type = Column(String, index=True)
    resume = Column(Text)
    extrait_cle = Column(String(200), default="")
    secteurs = Column(Text, default="[]")  # JSON
    pertinence_france = Column(Integer)
    force_signal = Column(Integer)
    traite_par_cycle = Column(String, nullable=True, index=True)  # §2 : signaux non traités relus au cycle complet


class EnvoiRapportRow(Base):
    __tablename__ = "envois_rapport"
    id = Column(Integer, primary_key=True, autoincrement=True)
    date_envoi = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    statut = Column(String, default="envoye")  # envoye | echec
    nb_destinataires = Column(Integer, default=0)
    objet = Column(String, default="")
    message_id = Column(String, nullable=True)


class ThemeRow(Base):
    __tablename__ = "themes"
    theme_id = Column(String, primary_key=True)
    titre = Column(String)
    type_convergence = Column(String)
    signal_ids = Column(Text, default="[]")
    description = Column(Text)
    force = Column(Integer)


class IdeeRow(Base):
    __tablename__ = "idees"
    idee_id = Column(String, primary_key=True)
    nom_provisoire = Column(String)
    pitch = Column(Text)
    theme_id = Column(String, nullable=True)
    signal_ids = Column(Text, default="[]")
    secteurs = Column(Text, default="[]")
    technique_generation = Column(String, default="")
    statut = Column(String, index=True, default="generee")
    date_creation = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    score = Column(Float, nullable=True)
    doublon_de = Column(String, nullable=True)
    embedding = Column(Text, nullable=True)  # JSON list (SQLite) ; pgvector.Vector en Postgres


class EvaluationRow(Base):
    __tablename__ = "evaluations"
    id = Column(Integer, primary_key=True, autoincrement=True)
    idee_id = Column(String, index=True)
    analyste = Column(String, index=True)
    payload = Column(Text)  # JSON de Evaluation


class AvisContraRow(Base):
    __tablename__ = "avis_contra"
    id = Column(Integer, primary_key=True, autoincrement=True)
    idee_id = Column(String, index=True)
    payload = Column(Text)


class VerdictRow(Base):
    __tablename__ = "verdicts"
    id = Column(Integer, primary_key=True, autoincrement=True)
    idee_id = Column(String, index=True)
    statut = Column(String, index=True)
    score = Column(Float)
    regle_eliminatoire = Column(String, nullable=True)
    justification = Column(Text)
    notes = Column(Text, default="{}")
    date = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class DossierRow(Base):
    __tablename__ = "dossiers"
    idee_id = Column(String, primary_key=True)
    nom = Column(String)
    secteur = Column(String, default="")
    score = Column(Float)
    statut = Column(String)
    chemin_fichier = Column(String)
    sources = Column(Text, default="[]")
    date = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    boucle_fact_check = Column(Integer, default=0)


class DecisionComiteRow(Base):
    __tablename__ = "decisions_comite"
    id = Column(Integer, primary_key=True, autoincrement=True)
    cycle_id = Column(String, index=True)
    idee_id = Column(String, index=True)
    decision = Column(String)
    justification = Column(Text)
    date = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class CoutCycleRow(Base):
    __tablename__ = "couts_cycle"
    cycle_id = Column(String, primary_key=True)
    type_cycle = Column(String)
    tokens_entree = Column(Integer, default=0)
    tokens_sortie = Column(Integer, default=0)
    appels_web_search = Column(Integer, default=0)
    cout_estime_eur = Column(Float, default=0.0)
    date = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class EtatSourceRow(Base):
    __tablename__ = "etat_sources"
    source_id = Column(String, primary_key=True)
    signaux_produits_30j = Column(Integer, default=0)
    dernier_signal = Column(DateTime, nullable=True)
    active = Column(Integer, default=1)


def get_engine():
    global IS_PG
    url = get_settings().database_url
    if use_studio_memory():
        # Mode 100 % Studio : SQLite fichier dans le conteneur (le worker est un process
        # longue durée, partagé entre activités) ; la cadence des envois passe par StudioMemory.
        url = "sqlite:////tmp/veille.db"
    IS_PG = url.startswith("postgresql")
    engine = create_engine(url, pool_pre_ping=True)
    if IS_PG:
        try:
            from pgvector.sqlalchemy import Vector  # noqa
            IdeeRow.embedding = Column(Vector(get_settings().embedding_dim), nullable=True)
        except Exception:
            pass
    Base.metadata.create_all(engine)
    return engine


def get_session(engine) -> Session:
    return Session(engine)


def set_embedding(row: IdeeRow, vec: list[float]) -> None:
    if IS_PG:
        row.embedding = vec
    else:
        row.embedding = json.dumps(vec)


def get_embedding(row: IdeeRow) -> list[float] | None:
    if row.embedding is None:
        return None
    if IS_PG:
        return list(row.embedding)
    return json.loads(row.embedding)


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(x * x for x in b))
    return dot / (na * nb) if na and nb else 0.0


def trouver_similaires(session: Session, vec: list[float], seuil: float = 0.85, top: int = 5) -> list[tuple[str, float]]:
    """Similarité vectorielle. pgvector (<=>) en Postgres, cosinus Python en SQLite."""
    if IS_PG:
        from sqlalchemy import text
        rows = session.execute(
            text("SELECT idee_id, 1 - (embedding <=> :v) AS sim FROM idees "
                 "WHERE embedding IS NOT NULL ORDER BY embedding <=> :v LIMIT :t"),
            {"v": str(vec), "t": top},
        ).all()
        return [(r[0], float(r[1])) for r in rows if r[1] >= seuil]
    out = []
    for row in session.execute(select(IdeeRow)).scalars():
        ev = get_embedding(row)
        if ev:
            sim = cosine(vec, ev)
            if sim >= seuil:
                out.append((row.idee_id, sim))
    out.sort(key=lambda x: x[1], reverse=True)
    return out[:top]


def use_studio_memory() -> bool:
    """True si la mémoire doit passer par la document_library Studio (pas de DATABASE_URL externe)."""
    url = get_settings().database_url
    return (not url) or url == "studio" or get_settings().studio_library_id != ""


def get_memory():
    """Mémoire : StudioMemory (100 % Studio) ou la couche SQL (Postgres/SQLite)."""
    if use_studio_memory():
        from .studio_memory import StudioMemory
        return StudioMemory()
    return None  # la couche SQL reste le backend par défaut
