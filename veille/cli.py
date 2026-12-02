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


@app.command("check-schemas")
def check_schemas():
    """Valide les schémas JSON de schemas/ contre les modèles Pydantic."""
    from .tests_helpers import validate_all_schemas
    validate_all_schemas()
    print("Tous les schémas JSON sont conformes aux modèles Pydantic.")


if __name__ == "__main__":
    app()
