"""Planificateur APScheduler : quotidien 7h, hebdomadaire lundi 8h, mensuel le 1er à 9h.
Lancement : python -m veille.pipeline.scheduler  (ou systemd/cron, voir docs/deploiement.md)."""
from __future__ import annotations

import logging

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from .cycles import cycle_hebdomadaire, cycle_mensuel, cycle_quotidien

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
log = logging.getLogger("veille.scheduler")


def run_scheduler() -> None:
    sched = BlockingScheduler(timezone="Europe/Paris")
    sched.add_job(cycle_quotidien, CronTrigger(hour=7, minute=0), id="quotidien",
                  name="Veille rapide quotidienne", max_instances=1, misfire_grace_time=3600)
    sched.add_job(cycle_hebdomadaire, CronTrigger(day_of_week="mon", hour=8, minute=0),
                  id="hebdomadaire", name="Cycle complet hebdomadaire", max_instances=1,
                  misfire_grace_time=7200)
    sched.add_job(cycle_mensuel, CronTrigger(day=1, hour=9, minute=0), id="mensuel",
                  name="Réévaluation mensuelle", max_instances=1, misfire_grace_time=7200)
    # §3.3 : envoi du rapport tous les jours à 8h heure de Paris (7h UTC en hiver),
    # l'envoi effectif n'a lieu que si >= 3 jours depuis le dernier envoi réussi
    from ..notifications.email import envoyer_rapport
    sched.add_job(envoyer_rapport, CronTrigger(hour=7, minute=0), id="envoi-rapport",
                  name="Envoi rapport si >= 3 jours depuis dernier envoi", max_instances=1,
                  misfire_grace_time=3600, kwargs={"dry_run": False})
    log.info("Planificateur démarré : quotidien 7h, hebdo lundi 8h, mensuel le 1er 9h, "
             "envoi rapport quotidien 8h (Paris) conditionné à 3 jours (Europe/Paris)")
    sched.start()


if __name__ == "__main__":
    run_scheduler()
