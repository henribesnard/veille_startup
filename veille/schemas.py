"""Schémas de données (Pydantic) : signaux, thèmes, idées, évaluations, verdict, méta-dossier.
Les schémas JSON équivalents sont dans schemas/*.json (tests de conformité)."""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, field_validator


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class SignalType(str, Enum):
    DOULEUR = "douleur"
    TENDANCE = "tendance"
    FRONTIERE_TECH = "frontiere_tech"
    REGLEMENTATION = "reglementation"
    FINANCEMENT = "financement"
    DONNEE_MACRO = "donnee_macro"
    LANCEMENT = "lancement"
    ECHEC = "echec"


class Signal(BaseModel):
    signal_id: str
    source: str
    url: str = ""
    date_publication: datetime = Field(default_factory=utcnow)
    type: SignalType
    resume: str
    extrait_cle: str = Field(default="", max_length=200)
    secteurs: list[str] = Field(default_factory=list)
    pertinence_france: int = Field(ge=0, le=5)
    force_signal: int = Field(ge=0, le=5)

    @field_validator("extrait_cle")
    @classmethod
    def extrait_max_15_mots(cls, v: str) -> str:
        # r\u00e8gle < 15 mots appliqu\u00e9e par troncature (et non par rejet) : un extrait trop long
        # ne doit pas faire \u00e9chouer tout un veilleur apr\u00e8s ses tentatives.
        mots = v.split()
        if len(mots) > 14:
            return " ".join(mots[:14]) + " \u2026"
        return v


class Theme(BaseModel):
    theme_id: str
    titre: str
    type_convergence: Literal["multi_sources", "tech_x_besoin", "reglementation_sans_outil", "tendance_macro"]
    signal_ids: list[str]
    description: str
    force: int = Field(ge=0, le=5)


class Idee(BaseModel):
    idee_id: str
    nom_provisoire: str
    pitch: str
    theme_id: str | None = None
    signal_ids: list[str] = Field(default_factory=list)
    secteurs: list[str] = Field(default_factory=list)
    technique_generation: str = ""
    statut: Literal["generee", "doublon", "fusionnee", "a_surveiller", "retenue", "rejetee"] = "generee"
    date_creation: datetime = Field(default_factory=utcnow)
    score: float | None = None
    doublon_de: str | None = None


class CritereNote(BaseModel):
    note: int = Field(ge=0, le=5)
    justification: str
    sources: list[str] = Field(default_factory=list)


class Evaluation(BaseModel):
    idee_id: str
    analyste: str
    probleme: CritereNote | None = None
    marche: CritereNote | None = None
    paiement: CritereNote | None = None
    timing: CritereNote | None = None
    concurrence: CritereNote | None = None
    faisabilite: CritereNote | None = None
    barrieres: CritereNote | None = None
    financements: CritereNote | None = None
    risques_reglementaires: CritereNote | None = None
    adequation_petit_fondateur: CritereNote | None = None
    synthese: str = ""


REGLES_ELIMINATOIRES = [
    "marche_non_solvable",
    "concurrent_dominant_deja_positionne_fr",
    "activite_illegale",
    "dependance_totale_plateforme",
    "aucune_preuve_du_probleme",
]


class AvisContra(BaseModel):
    idee_id: str
    raisons_echec: list[str]
    post_mortems: list[str] = Field(default_factory=list)
    dependances: list[str] = Field(default_factory=list)
    verdict_contra: str
    regles_eliminatoires_declenchees: list[Literal[
        "marche_non_solvable", "concurrent_dominant_deja_positionne_fr",
        "activite_illegale", "dependance_totale_plateforme",
        "aucune_preuve_du_probleme"]] = Field(default_factory=list)


class Verdict(BaseModel):
    idee_id: str
    statut: Literal["retenue", "a_surveiller", "rejetee", "donnees_insuffisantes"]
    score: float
    notes: dict[str, CritereNote] = Field(default_factory=dict)
    regle_eliminatoire: str | None = None
    justification: str
    date: datetime = Field(default_factory=utcnow)


class DossierMeta(BaseModel):
    idee_id: str
    nom: str
    secteur: str
    score: float
    statut: str
    date: datetime = Field(default_factory=utcnow)
    chemin_fichier: str
    sources: list[str] = Field(default_factory=list)


class CoutCycle(BaseModel):
    cycle_id: str
    type_cycle: Literal["quotidien", "hebdomadaire", "mensuel"]
    tokens_entree: int = 0
    tokens_sortie: int = 0
    appels_web_search: int = 0
    cout_estime_eur: float = 0.0
    date: datetime = Field(default_factory=utcnow)
