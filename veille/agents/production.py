"""Niveau 4 — Production : rédacteur de dossiers, vérificateur (fact-check),
éditeur du rapport périodique. Le vérificateur inclut un détecteur déterministe
d'affirmations chiffrées non sourcées (test anti-hallucination)."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from pydantic import BaseModel

from ..schemas import Idee, Verdict
from .base import AgentBase

# Chiffre (montant, %, nombre) non suivi d'une source ou d'une marque d'estimation
_CHIFFRE = re.compile(r"\d[\d\s.,]*\s?(?:milliards?|millions?|m€|M€|k€|€|%|milliers?|personnes?|entreprises?|habitants?|pme)", re.I)
_URL = re.compile(r"https?://\S+")
_MARQUEURS_OK = ("estimation", "non vérifié", "non verifie", "source :", "(source", "selon l", "d'après", "d'apres")


@dataclass
class RapportVerification:
    ok: bool
    claims_non_sourcedes: list[str] = field(default_factory=list)
    corrections: list[str] = field(default_factory=list)
    boucle: int = 0


def detecter_affirmations_non_sourcedees(texte: str) -> list[str]:
    """Détecte les affirmations contenant un chiffre sans URL ni marque (estimation/non vérifié)
    dans la même phrase. Déterministe, utilisé par le test anti-hallucination."""
    suspects = []
    texte_paragraphes = re.sub(r"(?<![.!?:])\n+", " ", texte)  # joint les retours à la ligne intra-paragraphe
    for phrase in re.split(r"(?<=[.!?])\s+", texte_paragraphes):
        if _CHIFFRE.search(phrase):
            if not _URL.search(phrase) and not any(m in phrase.lower() for m in _MARQUEURS_OK):
                suspects.append(phrase.strip()[:200])
    return suspects


class DossierWriter(AgentBase):
    name = "Rédacteur de dossiers"
    prompt_file = "18_redacteur.md"

    def run(self, idee: Idee, verdict: Verdict, contexte: str = "") -> str:
        user = ("Idée retenue (JSON) :\n" + idee.model_dump_json(ensure_ascii=False)
                + "\n\nVerdict du comité :\n" + verdict.model_dump_json(ensure_ascii=False)
                + (("\n\nContexte additionnel (signaux, évaluations) :\n" + contexte) if contexte else "")
                + "\n\nRédige le dossier complet (18 sections) en Markdown, en français.")
        return self.text(user)


class FactChecker(AgentBase):
    name = "Vérificateur (Fact-checker)"
    prompt_file = "19_verificateur.md"
    BOUCLE_MAX = 2

    def verifier(self, dossier_md: str, boucle: int = 0) -> RapportVerification:
        suspects = detecter_affirmations_non_sourcedees(dossier_md)
        rapport = RapportVerification(ok=len(suspects) == 0, claims_non_sourcedes=suspects, boucle=boucle)
        if suspects:
            rapport.corrections = [
                "Supprimer ou sourcer (URL + date) : " + s for s in suspects[:20]]
        return rapport

    def run_llm(self, dossier_md: str, boucle: int = 0) -> str:
        user = ("Dossier à fact-checker (Markdown) :\n\n" + dossier_md[:12000]
                + "\n\nVérifie chaque chiffre/affirmation, produis le rapport de vérification.")
        return self.text(user)


class Rapport(BaseModel):
    rapport: str


class ReportEditor(AgentBase):
    name = "Éditeur du rapport"
    prompt_file = "20_editeur.md"

    def run(self, resume_cycle: dict) -> str:
        user = ("Résumé du cycle (JSON) :\n"
                + json.dumps(resume_cycle, ensure_ascii=False, default=str)
                + "\n\nProduis le rapport de synthèse périodique en Markdown (1 page).")
        return self.text(user)
