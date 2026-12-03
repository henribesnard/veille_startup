"""Validation de conformité entre schemas/*.json et les modèles Pydantic."""
from __future__ import annotations

import json
from pathlib import Path

from .config import ROOT
from . import schemas

_PAIRS = {
    "signal.json": schemas.Signal,
    "theme.json": schemas.Theme,
    "idee.json": schemas.Idee,
    "evaluation.json": schemas.Evaluation,
    "verdict.json": schemas.Verdict,
    "dossier_meta.json": schemas.DossierMeta,
}


def validate_all_schemas() -> None:
    for fname, model in _PAIRS.items():
        js = json.loads((ROOT / "schemas" / fname).read_text(encoding="utf-8"))
        py = model.model_json_schema()
        for req in js.get("required", []):
            assert req in py.get("properties", {}), f"{fname}: champ requis absent du modèle: {req}"
