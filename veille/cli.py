"""CLI : python -m veille.cli <commande>
Commandes : quotidien | hebdomadaire | mensuel | scheduler | demo | check-schemas"""
from __future__ import annotations

import json
import sys

import typer

app = typer.Typer(help="veille_startup — système multi-agents de veille et dossiers startup")


@app.command()
def quotidien():
    from .pipeline.cycles import cycle_quotidien
    print(json.dumps(cycle_quotidien(), ensure_ascii=False, indent=2))


@app.command()
def hebdomadaire():
    from .pipeline.cycles import cycle_hebdomadaire
    print(json.dumps(cycle_hebdomadaire(), ensure_ascii=False, indent=2, default=str))


@app.command()
def mensuel():
    from .pipeline.cycles import cycle_mensuel
    print(json.dumps(cycle_mensuel(), ensure_ascii=False, indent=2, default=str))


@app.command()
def scheduler():
    from .pipeline.scheduler import run_scheduler
    run_scheduler()


@app.command()
def demo():
    """Cycle de démonstration en mode stub (aucune clé API requise)."""
    import os
    os.environ["VEILLE_LLM_MODE"] = "stub"
    from .pipeline.cycles import cycle_hebdomadaire
    print(json.dumps(cycle_hebdomadaire(), ensure_ascii=False, indent=2, default=str))


@app.command("check-sources")
def check_sources():
    """§2 — vérifie chaque source du registre : OK / vide / erreur + nombre d'items.
    Les échecs sont journalisés avec leur message (pas masqués)."""
    import logging
    logging.basicConfig(level=logging.ERROR)
    from veille.sources.base import HttpClient, fetch_source, load_registry
    client = HttpClient()
    ok = vide = erreur = 0
    for spec in load_registry():
        try:
            items = fetch_source(spec, client)
            if items:
                ok += 1
                print(f"OK      {spec.id:20s} {len(items):3d} items  ({spec.methode})")
            else:
                vide += 1
                print(f"VIDE    {spec.id:20s}   0 item   ({spec.methode})")
        except Exception as e:
            erreur += 1
            print(f"ERREUR  {spec.id:20s} {type(e).__name__}: {e}")
    total = ok + vide + erreur
    print(f"\nBilan : {ok}/{total} sources OK ({(100*ok/total if total else 0):.0f} %), "
          f"{vide} vides, {erreur} en erreur")


@app.command("envoyer-rapport")
def envoyer_rapport(dry_run: bool = typer.Option(False, "--dry-run", help="Écrit l'e-mail dans outputs/emails/ sans l'envoyer")):
    """§3 — envoie le rapport par e-mail (SMTP), ou le dépose en dry-run."""
    from .notifications.email import envoyer_rapport as _envoyer
    res = _envoyer(dry_run=dry_run)
    print(json.dumps(res, ensure_ascii=False, indent=2, default=str))


@app.command("check-schemas")
def check_schemas():
    """Valide les schémas JSON de schemas/ contre les modèles Pydantic."""
    from .tests_helpers import validate_all_schemas
    validate_all_schemas()
    print("Tous les schémas JSON sont conformes aux modèles Pydantic.")


if __name__ == "__main__":
    app()
