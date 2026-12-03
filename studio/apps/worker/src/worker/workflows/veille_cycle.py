"""Workflow Studio « veille-startup-cycle ».

Un seul workflow, piloté par le paramètre `type_cycle` :
- "quotidien"     : veille rapide (cron 0 6 * * * UTC = 7h Paris hiver)
- "hebdomadaire"  : cycle complet (cron 0 6 * * 1 UTC = lundi 7h Paris hiver)
- "mensuel"       : réévaluation mensuelle (cron 0 8 1 * * UTC)
- "rapport"       : envoi du rapport par e-mail via le connecteur Gmail
                    (cron 0 7 * * * UTC = 8h Paris hiver ; la cadence réelle de
                    3 jours est appliquée en code via la table envois_rapport)

Les activités réutilisent le package `veille` (agents, sources, DB).
"""
from __future__ import annotations

import asyncio
import datetime
from typing import Literal

import mistralai.workflows as workflows
from mistralai.workflows import Depends
from mistralai.workflows.plugins.mistralai.connectors import ToolCallClient, connector, uses_connectors

# Slot connecteur : le nom doit correspondre au connecteur enregistré dans Studio
# (l'utilisateur a ajouté son Gmail dans les connecteurs du workspace).
gmail_connector = connector("gmail", run_as="executor")  # credentials user du connecteur Studio (pas le SA du déploiement)


# retry_policy_max_attempts=1 : ne PAS rejouer un cycle de 70 min 3 fois (le schedule reprend).
# start_to_close_timeout explicite : le d\u00e9faut SDK est de 300 s, trop court pour un
# cycle complet (veille + analyse + dossiers) qui d\u00e9passe 15 min et se fait annuler.
@workflows.activity(name="veille-quotidienne", start_to_close_timeout=datetime.timedelta(minutes=45),
                     retry_policy_max_attempts=1)
async def activite_quotidien() -> dict:
    from veille.pipeline.cycles import cycle_quotidien
    # le package veille est sync (asyncio.run interne) : on l'exécute dans un thread
    # pour ne pas bloquer la boucle d'événements Temporal du worker
    return await asyncio.to_thread(cycle_quotidien)


@workflows.activity(name="cycle-complet", start_to_close_timeout=datetime.timedelta(hours=2),
                     retry_policy_max_attempts=1)
async def activite_hebdomadaire() -> dict:
    from veille.pipeline.cycles import cycle_hebdomadaire
    return await asyncio.to_thread(cycle_hebdomadaire)


@workflows.activity(name="cycle-mensuel", start_to_close_timeout=datetime.timedelta(hours=3),
                     retry_policy_max_attempts=1)
async def activite_mensuel() -> dict:
    from veille.pipeline.cycles import cycle_mensuel
    return await asyncio.to_thread(cycle_mensuel)


@workflows.activity(name="envoi-rapport-gmail", start_to_close_timeout=datetime.timedelta(hours=3),
                     retry_policy_max_attempts=1)
async def activite_rapport(
    destinataires: str,
    gmail: ToolCallClient = Depends(gmail_connector),
) -> dict:
    """Envoi du rapport via le connecteur Gmail du workspace (aucun SMTP en dur).

    La cadence de 3 jours est vérifiée en base avant l'envoi (table envois_rapport) ;
    un cycle complet est lancé si aucun n'a tourné depuis le dernier envoi.
    """
    from veille.notifications import email as notif_email
    from veille.config import get_settings

    s = get_settings()
    # la logique de cadence / contenu / cycle préalable reste dans le package veille
    res = await asyncio.to_thread(notif_email.envoyer_rapport, True)  # dry-run (peut lancer le cycle complet)
    if res.get("statut") == "reporte":
        return res

    # Construction et envoi via le connecteur Gmail
    from veille import db
    engine = db.get_engine()
    session = db.get_session(engine)
    try:
        depuis = notif_email.dernier_envoi_reussi(session)
        contenu = notif_email._collecter_contenu(session, depuis)
    finally:
        session.close()
    from datetime import datetime, timezone
    date_str = datetime.now(timezone.utc).strftime("%d/%m/%Y")
    n_ret = len(contenu["retenues"])
    n_surv = sum(1 for v in contenu["verdicts"] if v.statut == "a_surveiller")
    objet = f"[Veille startups] Rapport du {date_str} — {n_ret} idées retenues, {n_surv} à surveiller"
    corps_html = notif_email._corps_html(contenu, date_str)
    corps_texte = notif_email._corps_texte(contenu, date_str)
    to = destinataires or s.rapport_destinataires

    # Schéma exact du connecteur Studio "gmail" : send_email(to: [..], subject, body, htmlBody, attachments)
    args = {"to": [d.strip() for d in to.split(",") if d.strip()],
            "subject": objet, "body": corps_texte, "htmlBody": corps_html}
    try:
        await gmail.call_tool(tool_name="send_email", arguments=args)
        tool_utilise = "send_email"
    except Exception:
        await gmail.call_tool(tool_name="create_draft", arguments=args)
        tool_utilise = "create_draft"

    session = db.get_session(engine)
    try:
        session.add(db.EnvoiRapportRow(statut="envoye", nb_destinataires=len(to.split(",")),
                                       objet=objet))
        session.commit()
    finally:
        session.close()
    return {"statut": "envoye", "outil": tool_utilise, "objet": objet,
            "destinataires": to, "idees_retenues": n_ret}


# execution_timeout explicite : le d\u00e9faut SDK est de 3600 s, trop court pour un cycle
# hebdo complet (veille + 6 analystes + dossiers) qui d\u00e9passe 1 h.
@uses_connectors(gmail_connector)
@workflows.workflow.define(
    name="veille-startup-cycle",
    execution_timeout=datetime.timedelta(hours=4),
    workflow_display_name="Veille startups — cycle multi-agents",
    workflow_description=(
        "Veille stratégique FR/UE → signaux → idées → validation (comité) → dossiers, "
        "et envoi du rapport par e-mail (connecteur Gmail) tous les 3 jours à 8h (Paris)."
    ),
)
class VeilleStartupCycle:
    @workflows.workflow.entrypoint
    async def run(
        self,
        type_cycle: Literal["quotidien", "hebdomadaire", "mensuel", "rapport"] = "hebdomadaire",
        destinataires: str = "",
    ) -> dict:
        if type_cycle == "quotidien":
            return await activite_quotidien()
        if type_cycle == "mensuel":
            return await activite_mensuel()
        if type_cycle == "rapport":
            return await activite_rapport(destinataires)
        return await activite_hebdomadaire()
