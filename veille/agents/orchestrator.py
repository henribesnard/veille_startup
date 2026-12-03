"""Niveau 0 — Orchestrateur : lance les cycles, répartit les sources, suit le budget,
déclenche les étapes, journalise les décisions et gère erreurs/relantes."""
from __future__ import annotations

import json
import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import db
from ..config import get_settings, get_settings_yaml
from ..llm import BudgetDepasse, LLMClient
from ..schemas import CoutCycle, Signal
from ..sources.base import HttpClient
from .analysis import Aggregator, Deduplicator, IdeaGenerator
from .production import DossierWriter, FactChecker, ReportEditor
from .validation import ANALYSTES, Committee, DevilAdvocate
from .watchers import WATCHERS

log = logging.getLogger("veille.orchestrateur")


@dataclass
class Orchestrateur:
    llm: LLMClient = field(default_factory=LLMClient)
    engine: object = None
    prompt_file: str = "00_orchestrateur.md"

    def __post_init__(self):
        if self.engine is None:
            self.engine = db.get_engine()

    def _check_budget(self, cycle_id: str) -> None:
        s = get_settings()
        cout = self.llm.usage.cout_eur()
        if cout >= s.budget_max_eur_par_cycle:
            raise BudgetDepasse(
                f"Budget cycle {cycle_id} dépassé : {cout:.2f}€ >= {s.budget_max_eur_par_cycle}€")
        log.info("Budget cycle %s : %.2f€ / %.2f€", cycle_id, cout, s.budget_max_eur_par_cycle)

    def veille(self, session: Session, frequence: str, cycle_id: str = "") -> list[Signal]:
        signaux: list[Signal] = []
        # §2 : le cycle complet relit aussi les signaux non traités des cycles précédents
        if frequence == "hebdomadaire":
            rows = session.execute(
                select(db.SignalRow).where(db.SignalRow.traite_par_cycle.is_(None))).scalars().all()
            for r in rows:
                signaux.append(Signal(
                    signal_id=r.signal_id, source=r.source, url=r.url,
                    date_publication=r.date_publication or datetime.now(timezone.utc),
                    type=r.type, resume=r.resume, extrait_cle=r.extrait_cle,
                    secteurs=json.loads(r.secteurs or "[]"),
                    pertinence_france=r.pertinence_france, force_signal=r.force_signal))
            log.info("%d signaux non traités repris de la base", len(signaux))
        client = HttpClient()
        for cls in WATCHERS:
            try:
                signaux.extend(cls(self.llm).run(client, frequence))
                self._check_budget("veille")
            except BudgetDepasse:
                raise
            except Exception as e:
                log.warning("Veilleur %s en échec (1ère tentative) : %s — nouvelle tentative", cls.name, e)
                try:
                    signaux.extend(cls(self.llm).run(client, frequence))
                except Exception as e2:
                    log.error("Veilleur %s en échec définitif : %s", cls.name, e2)
        for s in signaux:
            row = db.SignalRow(
                signal_id=s.signal_id, source=s.source, url=s.url,
                date_publication=s.date_publication, type=s.type.value, resume=s.resume,
                extrait_cle=s.extrait_cle, secteurs=json.dumps(s.secteurs),
                pertinence_france=s.pertinence_france, force_signal=s.force_signal,
                traite_par_cycle=cycle_id or None)
            session.merge(row)
        session.commit()
        log.info("%d signaux stockés", len(signaux))
        return signaux

    def cycle_hebdomadaire(self, frequence: str = "hebdomadaire") -> dict:
        s = get_settings()
        cycle_id = f"hebdo-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:6]}"
        session = db.get_session(self.engine)
        budget_atteint = False
        try:
            signaux = self.veille(session, frequence, cycle_id)
            themes = Aggregator(self.llm).run(signaux)
            # §2 : secteurs exclus / prioritaires appliqués réellement
            if s.secteurs_exclus_list:
                themes = [th for th in themes if not any(
                    sec in s.secteurs_exclus_list for sec in
                    json.loads(next((r.secteurs for r in session.execute(select(db.SignalRow)).scalars() if r.signal_id in th.signal_ids), "[]")))]
            if s.secteurs_prio:
                themes.sort(key=lambda th: -sum(
                    1 for sid in th.signal_ids
                    for r in session.execute(select(db.SignalRow).where(db.SignalRow.signal_id == sid)).scalars()
                    if set(json.loads(r.secteurs or "[]")) & set(s.secteurs_prio)), reverse=True)
            for th in themes:  # §1.4 : les thèmes sont persistés
                session.merge(db.ThemeRow(
                    theme_id=th.theme_id, titre=th.titre, type_convergence=th.type_convergence,
                    signal_ids=json.dumps(th.signal_ids), description=th.description,
                    force=th.force))
            session.commit()
            idees = IdeaGenerator(self.llm).run(themes, max_idees=s.max_idees_generees)
            if s.secteurs_exclus_list:  # §2 : filtrage des idées sur secteurs exclus
                idees = [i for i in idees if not set(i.secteurs) & set(s.secteurs_exclus_list)]
            nouvelles = Deduplicator(self.llm).run(session, idees)
            a_analyser = [i for i in nouvelles][: s.max_idees_analysees]

            resultats = []
            for idee in a_analyser:
                try:
                    self._check_budget(cycle_id)
                except BudgetDepasse:
                    budget_atteint = True  # §2 : arrêt propre, on sauvegarde ce qui est déjà produit
                    log.error("Budget atteint au cycle %s : arrêt gracieux, rapport partiel", cycle_id)
                    break
                evaluations = [cls(self.llm).run(idee) for cls in ANALYSTES]
                avis = DevilAdvocate(self.llm).run(idee, evaluations)
                verdict = Committee(self.llm).run(idee, evaluations, avis)
                # §1.4 : évaluations et avis contradictoire persistés
                for ev in evaluations:
                    session.add(db.EvaluationRow(idee_id=idee.idee_id, analyste=ev.analyste,
                                                 payload=ev.model_dump_json()))
                session.add(db.AvisContraRow(idee_id=idee.idee_id, payload=avis.model_dump_json()))
                session.add(db.VerdictRow(
                    idee_id=idee.idee_id, statut=verdict.statut, score=verdict.score,
                    regle_eliminatoire=verdict.regle_eliminatoire,
                    justification=verdict.justification,
                    notes=json.dumps({k: v.model_dump() for k, v in verdict.notes.items()})))
                session.add(db.DecisionComiteRow(
                    cycle_id=cycle_id, idee_id=idee.idee_id, decision=verdict.statut,
                    justification=verdict.justification))
                row = session.get(db.IdeeRow, idee.idee_id)
                if row:
                    row.statut = verdict.statut
                    row.score = verdict.score
                resultats.append((idee, verdict))
            session.commit()

            retenues = [(i, v) for i, v in resultats if v.statut == "retenue"][: s.max_dossiers_par_cycle]
            if not retenues and resultats:
                # §4 : si aucune idée n'atteint le seuil, dossier de la meilleure idée marqué sous le seuil
                best = max(resultats, key=lambda iv: iv[1].score)
                retenues = [(best[0], best[1])]
                log.info("Aucune idée retenue : dossier de la meilleure idée (score %.2f, sous le seuil)", best[1].score)
            dossiers = []
            for idee, verdict in retenues:
                # §1.4 : le rédacteur reçoit idée + thème + signaux + 6 évaluations + avis + verdict
                theme = next((t for t in themes if t.theme_id == idee.theme_id), None)
                signaux_idee = [s for s in signaux if s.signal_id in idee.signal_ids]
                evals_idee = [json.loads(r.payload) for r in session.execute(
                    select(db.EvaluationRow).where(db.EvaluationRow.idee_id == idee.idee_id)).scalars()]
                avis_idee = session.execute(
                    select(db.AvisContraRow).where(db.AvisContraRow.idee_id == idee.idee_id)).scalars().first()
                contexte = json.dumps({
                    "theme": theme.model_dump(mode="json") if theme else None,
                    "signaux_sources": [s.model_dump(mode="json") for s in signaux_idee],
                    "evaluations": evals_idee,
                    "avis_contra": json.loads(avis_idee.payload) if avis_idee else None,
                }, ensure_ascii=False)
                md = DossierWriter(self.llm).run(idee, verdict, contexte)
                boucle = 0
                ok = False
                while boucle < FactChecker.BOUCLE_MAX:
                    rapport = FactChecker(self.llm).verifier(md, boucle)  # contrôle déterministe
                    llm_rapport = FactChecker(self.llm).run_llm(md, boucle)  # §2 : contrôle LLM avec lire_page
                    if rapport.ok:
                        ok = True
                        break
                    log.warning("Dossier %s : %d affirmations non sourcées, retour au rédacteur (boucle %d)",
                                idee.idee_id, len(rapport.claims_non_sourcedes), boucle + 1)
                    md = DossierWriter(self.llm).run(idee, verdict,
                                                     contexte="Corrections du vérificateur : "
                                                              + "; ".join(rapport.corrections))
                    boucle += 1
                statut_dossier = "retenue" if ok else "a_verifier"  # §2 : échec après 2 boucles -> a_verifier
                if not ok:
                    md = ("> **STATUT : a_verifier — le fact-check n'a pas validé ce dossier "
                          "après 2 boucles. Ne pas utiliser tel quel.**\n\n" + md)
                    log.error("Dossier %s marqué a_verifier", idee.idee_id)
                path = f"{s.outputs_dir}/dossiers/{cycle_id}_{idee.idee_id}.md"
                import os
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w", encoding="utf-8") as f:
                    f.write(md)
                import re as _re
                urls_citees = sorted(set(_re.findall(r"https?://[^\s)\]]+", md)))  # §1.4 : vraies URL
                session.add(db.DossierRow(
                    idee_id=idee.idee_id, nom=idee.nom_provisoire,
                    secteur=",".join(idee.secteurs), score=verdict.score,
                    statut=statut_dossier, chemin_fichier=path, boucle_fact_check=boucle,
                    sources=json.dumps(urls_citees)))
                dossiers.append(path)
            session.commit()

            resume = {
                "cycle_id": cycle_id,
                "signaux": len(signaux),
                "themes": len(themes),
                "idees_generees": len(idees),
                "idees_nouvelles": len(nouvelles),
                "idees_analysees": len(a_analyser),
                "verdicts": {
                    st: sum(1 for _, v in resultats if v.statut == st)
                    for st in ("retenue", "a_surveiller", "rejetee")},
                "dossiers": dossiers,
                "cout_eur": round(self.llm.usage.cout_eur(), 3),
                "budget_atteint": budget_atteint,
            }
            rapport = ReportEditor(self.llm).run(resume)
            if budget_atteint:
                rapport = "> **RAPPORT PARTIEL — budget atteint, cycle interrompu proprement.**\n\n" + rapport
            rpath = f"{s.outputs_dir}/rapports/{cycle_id}.md"
            import os
            os.makedirs(os.path.dirname(rpath), exist_ok=True)
            with open(rpath, "w", encoding="utf-8") as f:
                f.write(rapport)
            session.add(db.CoutCycleRow(
                cycle_id=cycle_id, type_cycle="hebdomadaire",
                tokens_entree=self.llm.usage.tokens_entree,
                tokens_sortie=self.llm.usage.tokens_sortie,
                appels_web_search=self.llm.usage.appels_web_search,
                cout_estime_eur=round(self.llm.usage.cout_eur(), 3)))
            session.commit()
            resume["rapport"] = rpath
            return resume
        finally:
            session.close()
