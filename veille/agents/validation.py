"""Niveau 3 — Validation : 5 analystes indépendants, avocat du diable, comité de notation.
Le comité calcule le score pondéré EN CODE (pas par le LLM) à partir de la grille de config."""
from __future__ import annotations

import json

from pydantic import BaseModel

from ..config import get_settings_yaml
from ..schemas import AvisContra, CritereNote, Evaluation, Idee, Verdict
from .base import AgentBase


class Analyst(AgentBase):
    analyste_id: str = ""
    prompt_file: str = ""

    def run(self, idee: Idee) -> Evaluation:
        user = ("Idée à évaluer (JSON) :\n" + idee.model_dump_json(ensure_ascii=False)
                + "\n\nÉvalue selon TA spécialité uniquement, en JSON conforme au schéma Evaluation.")
        ev = self.structured(user, Evaluation)
        # §1.3 : analyste et idee_id sont attribués EN CODE, jamais par le LLM
        ev.analyste = self.analyste_id
        ev.idee_id = idee.idee_id
        return ev


class AnalysteMarche(Analyst):
    name = "Analyste Marché France"
    analyste_id = "marche"
    prompt_file = "11_analyste_marche.md"


class AnalysteConcurrence(Analyst):
    name = "Analyste Concurrence"
    analyste_id = "concurrence"
    prompt_file = "12_analyste_concurrence.md"


class AnalysteReglementaire(Analyst):
    name = "Analyste Réglementaire & Juridique"
    analyste_id = "reglementaire"
    prompt_file = "13_analyste_reglementaire.md"


class AnalysteTechnique(Analyst):
    name = "Analyste Technique"
    analyste_id = "technique"
    prompt_file = "14_analyste_technique.md"


class AnalysteFinancement(Analyst):
    name = "Analyste Financement"
    analyste_id = "financement"
    prompt_file = "15_analyste_financement.md"


class AnalysteProblemeTiming(Analyst):
    name = "Analyste Problème & Timing"
    analyste_id = "probleme_timing"
    prompt_file = "21_analyste_probleme_timing.md"


ANALYSTES: list[type[Analyst]] = [
    AnalysteMarche, AnalysteConcurrence, AnalysteReglementaire,
    AnalysteTechnique, AnalysteFinancement, AnalysteProblemeTiming,
]

CRITERES_PAR_ANALYSTE = {
    "marche": ["marche", "paiement"],
    "concurrence": ["concurrence"],
    "reglementaire": ["risques_reglementaires"],
    "technique": ["faisabilite", "barrieres"],
    "financement": ["financements"],
    "probleme_timing": ["probleme", "timing", "adequation_petit_fondateur"],
}

TOUS_CRITERES = ["probleme", "marche", "paiement", "timing", "concurrence",
                 "faisabilite", "barrieres", "financements", "risques_reglementaires",
                 "adequation_petit_fondateur"]


class DevilAdvocate(AgentBase):
    name = "Avocat du diable"
    prompt_file = "16_avocat_du_diable.md"

    def run(self, idee: Idee, evaluations: list[Evaluation]) -> AvisContra:
        user = ("Idée :\n" + idee.model_dump_json(ensure_ascii=False)
                + "\n\nÉvaluations des analystes (à critiquer, pas à recopier) :\n"
                + json.dumps([e.model_dump(mode="json") for e in evaluations], ensure_ascii=False))
        return self.structured(user, AvisContra)


class Committee(AgentBase):
    name = "Comité de notation"
    prompt_file = "17_comite.md"

    def _poids(self) -> dict[str, float]:
        return get_settings_yaml()["grille_notation"]["poids"]

    def _seuils(self) -> dict[str, float]:
        return get_settings_yaml()["grille_notation"]["seuils"]

    def score(self, notes: dict[str, CritereNote]) -> float:
        poids = self._poids()
        total = 0.0
        somme_poids = 0.0
        for crit, note in notes.items():
            p = poids.get(crit, 0)
            total += note.note * p
            somme_poids += p
        return round(total / somme_poids, 2) if somme_poids else 0.0

    def run(self, idee: Idee, evaluations: list[Evaluation],
            avis: AvisContra | None = None) -> Verdict:
        notes: dict[str, CritereNote] = {}
        for ev in evaluations:
            # §1.3 : on se fie à l'analyste_id posé en code par la classe, pas au texte du LLM
            for crit in CRITERES_PAR_ANALYSTE.get(ev.analyste, []):
                n = getattr(ev, crit, None)
                if n:
                    notes[crit] = n
        manquants = [c for c in TOUS_CRITERES if c not in notes]
        seuils = self._seuils()
        if manquants:
            # §1.3 : aucun 3/5 par défaut — idée exclue des « retenues »
            return Verdict(idee_id=idee.idee_id, statut="donnees_insuffisantes", score=0.0,
                           notes=notes,
                           justification=f"Critères manquants (non notés par les analystes) : "
                                         f"{', '.join(manquants)}. Idée exclue des retenues.")
        score = self.score(notes)
        regle = None
        if avis and avis.regles_eliminatoires_declenchees:
            regle = avis.regles_eliminatoires_declenchees[0]
        if regle:
            statut = "rejetee"
        elif score >= seuils["retenue"]:
            statut = "retenue"
        elif score >= seuils["a_surveiller"]:
            statut = "a_surveiller"
        else:
            statut = "rejetee"
        return Verdict(idee_id=idee.idee_id, statut=statut, score=score, notes=notes,
                       regle_eliminatoire=regle,
                       justification=f"Score pondéré {score}/5 (seuils: retenue≥{seuils['retenue']}, "
                                     f"à surveiller≥{seuils['a_surveiller']}). "
                                     + (avis.verdict_contra if avis else ""))
