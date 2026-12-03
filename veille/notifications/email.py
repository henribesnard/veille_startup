"""§3 — Envoi du rapport par e-mail tous les 3 jours.

SMTP Gmail (smtp.gmail.com:587, STARTTLS) avec mot de passe d'application Google
(validation en 2 étapes requise), choisi car gratuit et fiable pour un volume faible ;
remplaçable par un service transactionnel (Brevo, Resend) via les mêmes variables.

Cadence : un déclenchement QUOTIDIEN (GitHub Actions 7h UTC = 8h Paris hiver, APScheduler)
envoie seulement si >= 3 jours depuis le dernier envoi réussi (table envois_rapport).
Avant l'envoi, lance un cycle complet si aucun n'a tourné depuis le dernier envoi.
"""
from __future__ import annotations

import json
import logging
import smtplib
import time
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path

from sqlalchemy import select

from .. import db
from ..config import ROOT, get_settings

log = logging.getLogger("veille.email")

INTERVALLE_JOURS = 3


def _envoyer_ou_dry_run(c: dict, depuis, s, dry_run: bool, mem=None) -> dict:
    from datetime import datetime, timezone
    date_str = datetime.now(timezone.utc).strftime("%d/%m/%Y")
    n_ret = len(c["retenues"])
    n_surv = sum(1 for v in c["verdicts"] if v.statut == "a_surveiller")
    objet = f"[Veille startups] Rapport du {date_str} — {n_ret} idées retenues, {n_surv} à surveiller"
    destinataires = [d.strip() for d in s.rapport_destinataires.split(",") if d.strip()]
    if not destinataires:
        return {"statut": "echec", "raison": "RAPPORT_DESTINATAIRES vide"}
    msg = EmailMessage()
    msg["Subject"] = objet
    msg["From"] = s.smtp_user or "veille-startup"
    msg["To"] = ", ".join(destinataires)
    msg.set_content(_corps_texte(c, date_str))
    msg.add_alternative(_corps_html(c, date_str), subtype="html")
    if dry_run:
        outdir = ROOT / s.outputs_dir / "emails"
        outdir.mkdir(parents=True, exist_ok=True)
        path = outdir / f"rapport_{date_str.replace('/', '-')}.eml"
        path.write_bytes(msg.as_bytes())
        if mem is not None:
            mem.add_envoi("dry-run", objet)
        return {"statut": "dry-run", "fichier": str(path), "objet": objet,
                "destinataires": destinataires, "idees_retenues": n_ret}
    dernier_err = None
    for tentative in range(1, 4):
        try:
            with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=30) as smtp:
                smtp.starttls()
                smtp.login(s.smtp_user, s.smtp_password)
                smtp.send_message(msg)
            if mem is not None:
                mem.add_envoi("envoye", objet)
            return {"statut": "envoye", "objet": objet, "destinataires": destinataires,
                    "tentative": tentative, "date": datetime.now(timezone.utc).isoformat()}
        except Exception as e:
            dernier_err = str(e)
            log.error("Échec envoi rapport (tentative %d/3) : %s", tentative, e)
            time.sleep(10 * tentative)
    if mem is not None:
        mem.add_envoi("echec", objet)
    return {"statut": "echec", "erreur": dernier_err}


def dernier_envoi_reussi(session) -> datetime | None:
    row = session.execute(
        select(db.EnvoiRapportRow)
        .where(db.EnvoiRapportRow.statut == "envoye")
        .order_by(db.EnvoiRapportRow.date_envoi.desc())).scalars().first()
    return row.date_envoi if row else None


def au_moins_3_jours_depuis(session, depuis: datetime | None) -> bool:
    if depuis is None:
        return True
    if depuis.tzinfo is None:
        depuis = depuis.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc) - depuis >= timedelta(days=INTERVALLE_JOURS)


def _collecter_contenu(session, depuis: datetime | None) -> dict:
    """Tout ce qui a été produit depuis le dernier envoi (pas seulement le dernier cycle)."""
    q_dossiers = select(db.DossierRow)
    q_verdicts = select(db.VerdictRow)
    q_signaux = select(db.SignalRow).where(db.SignalRow.force_signal >= 4)
    q_couts = select(db.CoutCycleRow)
    if depuis is not None:
        if depuis.tzinfo is None:
            depuis = depuis.replace(tzinfo=timezone.utc)
        q_dossiers = q_dossiers.where(db.DossierRow.date > depuis)
        q_verdicts = q_verdicts.where(db.VerdictRow.date > depuis)
        q_signaux = q_signaux.where(db.SignalRow.date_publication > depuis)
        q_couts = q_couts.where(db.CoutCycleRow.date > depuis)
    dossiers = session.execute(q_dossiers).scalars().all()
    verdicts = session.execute(q_verdicts).scalars().all()
    signaux = session.execute(q_signaux).scalars().all()
    couts = session.execute(q_couts).scalars().all()
    cout_eur = sum(c.cout_estime_eur for c in couts)
    tokens = sum(c.tokens_entree + c.tokens_sortie for c in couts)
    web = sum(c.appels_web_search for c in couts)
    retenues = [d for d in dossiers if d.statut == "retenue"]
    a_verifier = [d for d in dossiers if d.statut == "a_verifier"]
    return {"dossiers": dossiers, "retenues": retenues, "a_verifier": a_verifier,
            "verdicts": verdicts, "signaux_forts": signaux[:5],
            "cout_eur": round(cout_eur, 2), "tokens": tokens, "web_search": web}


def _corps_html(c: dict, date_str: str) -> str:
    lignes = [f"<h2>Rapport de veille startups — {date_str}</h2>",
              "<p><b>Synthèse :</b> "
              f"{len(c['retenues'])} idée(s) retenue(s), "
              f"{sum(1 for v in c['verdicts'] if v.statut == 'a_surveiller')} à surveiller, "
              f"{sum(1 for v in c['verdicts'] if v.statut == 'rejetee')} rejetée(s) depuis le dernier envoi. "
              f"Coût de la période : {c['cout_eur']} € ({c['tokens']} tokens, {c['web_search']} recherches web).</p>"]
    if c["retenues"]:
        lignes.append("<h3>Idées retenues</h3><table border='1' cellpadding='4'><tr><th>Nom</th><th>Secteur</th><th>Score</th><th>Pitch</th></tr>")
        for d in c["retenues"]:
            pitch = next((json.loads(r.payload).get("pitch", "") for r in []), "")
            lignes.append(f"<tr><td>{d.nom}</td><td>{d.secteur}</td><td>{d.score}</td><td>{d.chemin_fichier}</td></tr>")
        lignes.append("</table>")
    if c["signaux_forts"]:
        lignes.append("<h3>5 signaux forts de la période</h3><ul>")
        for s in c["signaux_forts"]:
            lignes.append(f"<li><a href='{s.url}'>{s.resume[:120]}</a> ({s.source})</li>")
        lignes.append("</ul>")
    if c["a_verifier"]:
        lignes.append("<h3>Dossiers marqués a_verifier</h3><ul>")
        for d in c["a_verifier"]:
            lignes.append(f"<li>{d.nom} ({d.chemin_fichier})</li>")
        lignes.append("</ul>")
    lignes.append(f"<p>Coût période : {c['cout_eur']} € — {c['tokens']} tokens — {c['web_search']} recherches web.</p>")
    return "\n".join(lignes)


def _corps_texte(c: dict, date_str: str) -> str:
    l = [f"Rapport de veille startups — {date_str}", ""]
    l.append(f"Idées retenues : {len(c['retenues'])} ; à surveiller : "
             f"{sum(1 for v in c['verdicts'] if v.statut == 'a_surveiller')} ; rejetées : "
             f"{sum(1 for v in c['verdicts'] if v.statut == 'rejetee')}.")
    for d in c["retenues"]:
        l.append(f"- {d.nom} (score {d.score}, {d.secteur}) : {d.chemin_fichier}")
    for s in c["signaux_forts"]:
        l.append(f"Signal fort : {s.resume[:100]} — {s.url}")
    l.append(f"Coût période : {c['cout_eur']} € ({c['tokens']} tokens, {c['web_search']} web).")
    return "\n".join(l)


def envoyer_rapport(dry_run: bool = False) -> dict:
    s = get_settings()
    if db.use_studio_memory():
        from ..studio_memory import StudioMemory
        mem = StudioMemory()
        depuis = mem.dernier_envoi_reussi()
        if not au_moins_3_jours_depuis(None, depuis):
            return {"statut": "reporte", "raison": f"dernier envoi il y a moins de {INTERVALLE_JOURS} jours",
                    "dernier_envoi": depuis.isoformat() if depuis else None}
        if depuis is None:
            from ..pipeline.cycles import cycle_hebdomadaire
            cycle_hebdomadaire()
        engine = db.get_engine()
        session = db.get_session(engine)
        try:
            c = _collecter_contenu(session, depuis)
        finally:
            session.close()
        return _envoyer_ou_dry_run(c, depuis, s, dry_run, mem)
    engine = db.get_engine()
    session = db.get_session(engine)
    try:
        depuis = dernier_envoi_reussi(session)
        if not au_moins_3_jours_depuis(session, depuis):
            return {"statut": " reporte", "raison": f"dernier envoi il y a moins de {INTERVALLE_JOURS} jours",
                    "dernier_envoi": depuis.isoformat() if depuis else None}
        # §3.3 : lancer un cycle complet si aucun depuis le dernier envoi
        dernier_cycle = session.execute(
            select(db.CoutCycleRow).where(db.CoutCycleRow.type_cycle == "hebdomadaire")
            .order_by(db.CoutCycleRow.date.desc())).scalars().first()
        if dernier_cycle is None or (depuis is not None and
                              (dernier_cycle.date < depuis if dernier_cycle.date.tzinfo is None
                               else dernier_cycle.date.replace(tzinfo=timezone.utc) < depuis)):
            from ..pipeline.cycles import cycle_hebdomadaire
            log.info("Aucun cycle complet depuis le dernier envoi : lancement avant envoi")
            cycle_hebdomadaire()

        c = _collecter_contenu(session, depuis)
        date_str = datetime.now(timezone.utc).strftime("%d/%m/%Y")
        n_ret = len(c["retenues"])
        n_surv = sum(1 for v in c["verdicts"] if v.statut == "a_surveiller")
        objet = f"[Veille startups] Rapport du {date_str} — {n_ret} idées retenues, {n_surv} à surveiller"
        destinataires = [d.strip() for d in s.rapport_destinataires.split(",") if d.strip()]
        if not destinataires:
            return {"statut": "echec", "raison": "RAPPORT_DESTINATAIRES vide"}

        msg = EmailMessage()
        msg["Subject"] = objet
        msg["From"] = s.smtp_user
        msg["To"] = ", ".join(destinataires)
        msg.set_content(_corps_texte(c, date_str))
        msg.add_alternative(_corps_html(c, date_str), subtype="html")
        for d in c["dossiers"]:  # pièces jointes : dossiers .md depuis le dernier envoi
            p = ROOT / d.chemin_fichier
            if p.exists():
                msg.add_attachment(p.read_bytes(), maintype="text", subtype="markdown",
                                   filename=p.name)

        if dry_run:
            outdir = ROOT / s.outputs_dir / "emails"
            outdir.mkdir(parents=True, exist_ok=True)
            path = outdir / f"rapport_{date_str.replace('/', '-')}.eml"
            path.write_bytes(msg.as_bytes())
            session.add(db.EnvoiRapportRow(statut="dry-run", nb_destinataires=len(destinataires), objet=objet))
            session.commit()
            return {"statut": "dry-run", "fichier": str(path), "objet": objet,
                    "destinataires": destinataires, "idees_retenues": n_ret}

        # envoi réel : 3 tentatives espacées
        dernier_err = None
        for tentative in range(1, 4):
            try:
                with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=30) as smtp:
                    smtp.starttls()
                    smtp.login(s.smtp_user, s.smtp_password)
                    info = smtp.send_message(msg)
                session.add(db.EnvoiRapportRow(statut="envoye", nb_destinataires=len(destinataires),
                                               objet=objet, message_id=msg["Message-ID"]))
                session.commit()
                log.info("Rapport envoyé à %s (tentative %d)", destinataires, tentative)
                return {"statut": "envoye", "objet": objet, "destinataires": destinataires,
                        "tentative": tentative, "date": datetime.now(timezone.utc).isoformat()}
            except Exception as e:
                dernier_err = str(e)
                log.error("Échec envoi rapport (tentative %d/3) : %s", tentative, e)
                time.sleep(10 * tentative)
        session.add(db.EnvoiRapportRow(statut="echec", nb_destinataires=len(destinataires), objet=objet))
        session.commit()
        return {"statut": "echec", "erreur": dernier_err}
    finally:
        session.close()
