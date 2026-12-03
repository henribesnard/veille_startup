"""Vérifie que les sorties des agents respectent les schémas (Pydantic + JSON)."""
import json
from datetime import datetime, timezone

import pytest

from veille import schemas
from veille.tests_helpers import validate_all_schemas


def sample_signal(**kw):
    base = dict(
        signal_id="sig_1", source="hn_ask",
        url="https://news.ycombinator.com/item?id=1",
        date_publication=datetime.now(timezone.utc),
        type=schemas.SignalType.DOULEUR,
        resume="Des utilisateurs demandent un outil X",
        extrait_cle="quelqu'un peut faire un outil pour ça",
        secteurs=["saas"], pertinence_france=4, force_signal=3,
    )
    base.update(kw)
    return schemas.Signal(**base)


def test_signal_valide():
    s = sample_signal()
    assert s.pertinence_france == 4
    json.loads(s.model_dump_json())


def test_signal_extrait_trop_long_tronque():
    # règle < 15 mots appliquée par troncature (un extrait long ne doit pas faire échouer un veilleur)
    s = sample_signal(extrait_cle="voici un extrait vraiment beaucoup trop long qui depasse largement les quinze mots autorisés et invalide")
    assert len(s.extrait_cle.split()) <= 15
    assert s.extrait_cle.endswith("…")


def test_signal_scores_bornes():
    with pytest.raises(Exception):
        sample_signal(force_signal=6)
    with pytest.raises(Exception):
        sample_signal(pertinence_france=-1)


def test_types_signal_enum():
    assert {t.value for t in schemas.SignalType} == {
        "douleur", "tendance", "frontiere_tech", "reglementation",
        "financement", "donnee_macro", "lancement", "echec"}


def test_verdict_statuts():
    v = schemas.Verdict(idee_id="ide_1", statut="retenue", score=3.8, justification="ok")
    assert v.statut == "retenue"
    with pytest.raises(Exception):
        schemas.Verdict(idee_id="ide_1", statut="inconnu", score=3.0, justification="x")


def test_conformite_schemas_json():
    validate_all_schemas()
