"""Crée les schedules du workflow dans Studio (à exécuter une fois, avec la CLI Mistral
connectée au workspace) :

    python studio/scripts/create_schedules.py

Horaires en UTC (Paris = UTC+1 hiver / UTC+2 été) :
- veille rapide quotidienne : 0 6 * * *   (7h Paris hiver)
- cycle complet hebdomadaire : 0 6 * * 1  (lundi 7h Paris hiver)
- réévaluation mensuelle     : 0 8 1 * *   (1er du mois 9h Paris hiver)
- envoi rapport (tous les jours 8h Paris hiver, cadence 3 jours appliquée en code) : 0 7 * * *
"""
import asyncio
import os

from mistralai.client import Mistral
from mistralai.workflows.models import ScheduleDefinition

WORKFLOW = "veille-startup-cycle"

SCHEDULES = [
    ("veille-quotidienne", {"type_cycle": "quotidien"}, ["0 6 * * *"]),
    ("cycle-hebdomadaire", {"type_cycle": "hebdomadaire"}, ["0 6 * * 1"]),
    ("cycle-mensuel", {"type_cycle": "mensuel"}, ["0 8 1 * *"]),
    ("envoi-rapport", {"type_cycle": "rapport"}, ["0 7 * * *"]),
]


async def main() -> None:
    client = Mistral(api_key=os.environ.get("MISTRAL_API_KEY"))
    for name, payload, crons in SCHEDULES:
        resp = await client.workflows.schedules.schedule_workflow(
            workflow_identifier=WORKFLOW,
            schedule=ScheduleDefinition(input=payload, cron_expressions=crons),
        )
        print(f"schedule '{name}' créé : {resp.schedule_id} ({crons})")


if __name__ == "__main__":
    asyncio.run(main())
