"""Niveau 1 — les 7 veilleurs. Chaque veilleur : récupère les RawItem de ses sources
(API/RSS/MCP via le registre), puis normalise en Signaux via le LLM (modèle de tri)."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone

from pydantic import BaseModel

from ..config import get_settings
from ..llm import LLMClient
from ..schemas import Signal
from ..sources.base import HttpClient, RawItem, SourceSpec, fetch_source, load_registry
from .base import AgentBase


class SignalList(BaseModel):
    signaux: list[Signal]


class Watcher(AgentBase):
    watcher_id: str = ""
    prompt_file: str = ""
    default_model_role = "tri"
    source_types: tuple[str, ...] = ()  # types de signaux attendus, indicatif

    def collect(self, client: HttpClient, frequence: str | None = None) -> list[RawItem]:
        items: list[RawItem] = []
        for spec in load_registry():
            if spec.agent != self.watcher_id:
                continue
            if frequence and spec.frequence not in (frequence,):
                continue
            try:
                items.extend(fetch_source(spec, client))
            except Exception:
                continue  # l'orchestrateur journalise et retente
        return items

    def normalize(self, items: list[RawItem]) -> list[Signal]:
        if not items:
            return []
        batch = items[:60]
        user = (
            "Voici des items bruts collectés. Normalise-les en signaux conformes au schéma.\n"
            "Un signal par item pertinent uniquement (ignore le bruit).\n\n"
            + json.dumps([{
                "source": it.source_id, "titre": it.title, "url": it.url,
                "texte": it.text[:1200],
                "date": it.date.isoformat() if it.date else None,
                "meta": it.meta,
            } for it in batch], ensure_ascii=False)
        )
        out = self.structured(user, SignalList)
        for s in out.signaux:
            if not s.signal_id:
                s.signal_id = hashlib.md5(
                    f"{s.source}|{s.resume[:80]}".encode()).hexdigest()[:16]
            if s.date_publication.tzinfo is None:
                s.date_publication = s.date_publication.replace(tzinfo=timezone.utc)
        return out.signaux

    def run(self, client: HttpClient | None = None, frequence: str | None = None) -> list[Signal]:
        return self.normalize(self.collect(client or HttpClient(), frequence))


class VeilleurBesoins(Watcher):
    name = "Veilleur Besoins & Douleurs"
    watcher_id = "veilleur_besoins"
    prompt_file = "01_veilleur_besoins.md"


class VeilleurStartups(Watcher):
    name = "Veilleur Startups & Marché"
    watcher_id = "veilleur_startups"
    prompt_file = "02_veilleur_startups.md"


class VeilleurRecherche(Watcher):
    name = "Veilleur Recherche & Frontières"
    watcher_id = "veilleur_recherche"
    prompt_file = "03_veilleur_recherche.md"
    default_model_role = "analyse"


class VeilleurTech(Watcher):
    name = "Veilleur Tech émergente & Open source"
    watcher_id = "veilleur_tech"
    prompt_file = "04_veilleur_tech.md"


class VeilleurFinancements(Watcher):
    name = "Veilleur Politiques publiques & Financements"
    watcher_id = "veilleur_financements"
    prompt_file = "05_veilleur_financements.md"


class VeilleurReglementation(Watcher):
    name = "Veilleur Réglementation"
    watcher_id = "veilleur_reglementation"
    prompt_file = "06_veilleur_reglementation.md"


class VeilleurSociete(Watcher):
    name = "Veilleur Société & Données"
    watcher_id = "veilleur_societe"
    prompt_file = "07_veilleur_societe.md"


WATCHERS: list[type[Watcher]] = [
    VeilleurBesoins, VeilleurStartups, VeilleurRecherche, VeilleurTech,
    VeilleurFinancements, VeilleurReglementation, VeilleurSociete,
]


def run_watcher(cls: type[Watcher], llm: LLMClient | None = None,
                client: HttpClient | None = None, frequence: str | None = None) -> list[Signal]:
    return cls(llm).run(client, frequence)
