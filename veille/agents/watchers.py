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
        if get_settings().veille_llm_mode == "stub":
            return []  # §2 : en mode stub, pas d'appel réseau, les signaux sont simulés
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
            if get_settings().veille_llm_mode == "stub":
                return self._signaux_stub()  # §2 : la démo traverse tout le pipeline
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
            # §2 : signal_id généré EN CODE (hash contenu + date), jamais par le LLM
            s.signal_id = "sig_" + hashlib.md5(
                f"{s.source}|{s.date_publication.isoformat()}|{s.resume[:120]}".encode()).hexdigest()[:16]
            if s.date_publication.tzinfo is None:
                s.date_publication = s.date_publication.replace(tzinfo=timezone.utc)
        return out.signaux

    def _signaux_stub(self) -> list[Signal]:
        """Signaux simulés déterministes pour la démo sans clé API."""
        base = [
            ("douleur", "Les PME françaises ne savent pas comment se préparer à la facturation électronique obligatoire", ["fintech"], 5, 4),
            ("reglementation", "Calendrier facturation électronique 2026-2027 confirmé par décret", ["fintech", "reglementation"], 5, 5),
            ("tendance", "Forte croissance des outils de conformité CSRD pour PME européennes", ["saas"], 4, 4),
            ("frontiere_tech", "Nouveaux modèles d'extraction structurée de documents financiers", ["fintech"], 4, 3),
            ("financement", "Nouvel appel à projets France 2030 sur la souveraineté numérique des PME", ["saas"], 4, 4),
        ]
        return [Signal(
            signal_id="sig_" + hashlib.md5(f"{self.watcher_id}{i}".encode()).hexdigest()[:16],
            source=f"stub_{self.watcher_id}", url="https://example.org/stub",
            date_publication=datetime.now(timezone.utc),
            type=ty, resume=res, extrait_cle=res.split(" ")[:12].__str__()[:0] or "extrait simulé démo",
            secteurs=sec, pertinence_france=pf, force_signal=fs)
            for i, (ty, res, sec, pf, fs) in enumerate(base)]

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
