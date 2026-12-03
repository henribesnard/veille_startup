"""Le workflow Studio doit s'enregistrer sous le nom attendu, avec le slot Gmail déclaré."""
import sys
from pathlib import Path

STUDIO = Path(__file__).resolve().parent.parent / "studio" / "apps" / "worker" / "src"
sys.path.insert(0, str(STUDIO))


def test_workflow_enregistre_et_slot_gmail():
    import worker.workflows.veille_cycle as vc
    assert vc.VeilleStartupCycle is not None
    # le slot connecteur Gmail est déclaré au niveau module
    assert vc.gmail_connector is not None
    # les 4 activités existent
    for act in ("activite_quotidien", "activite_hebdomadaire", "activite_mensuel", "activite_rapport"):
        assert hasattr(vc, act)


def test_workflow_name_dans_definition():
    import mistralai.workflows as workflows
    import worker.workflows.veille_cycle as vc
    # le décorateur @workflow.define porte le nom utilisé par schedule_workflow
    meta = getattr(vc.VeilleStartupCycle, "_workflow_meta", None) or getattr(
        vc.VeilleStartupCycle, "__workflow__", None)
    src = Path(vc.__file__).read_text(encoding="utf-8")
    assert 'name="veille-startup-cycle"' in src


def test_activities_timeouts_suffisants():
    """Le d\u00e9faut SDK start_to_close_timeout=300s annulait le cycle hebdo (>15 min) :
    les activit\u00e9s longues doivent d\u00e9clarer un timeout explicite plus grand."""
    import worker.workflows.veille_cycle as vc
    src = Path(vc.__file__).read_text(encoding="utf-8")
    assert 'name="cycle-complet", start_to_close_timeout=datetime.timedelta(hours=2)' in src
    assert 'name="cycle-mensuel", start_to_close_timeout=datetime.timedelta(hours=3)' in src
    assert 'name="veille-quotidienne", start_to_close_timeout=datetime.timedelta(minutes=45)' in src
    assert 'name="envoi-rapport-gmail", start_to_close_timeout=datetime.timedelta(hours=3)' in src


def test_workflow_execution_timeout_4h():
    """Le d\u00e9faut execution_timeout=3600s coupait le cycle hebdo \u00e0 1 h."""
    import worker.workflows.veille_cycle as vc
    src = Path(vc.__file__).read_text(encoding="utf-8")
    assert "execution_timeout=datetime.timedelta(hours=4)" in src


def test_activities_sans_retry_temporal():
    """retry_policy_max_attempts=1 : un cycle de 70 min ne doit pas \u00eatre rejou\u00e9 3 fois."""
    import worker.workflows.veille_cycle as vc
    src = Path(vc.__file__).read_text(encoding="utf-8")
    for act in ("veille-quotidienne", "cycle-complet", "cycle-mensuel", "envoi-rapport-gmail"):
        assert f'name="{act}"' in src
    assert src.count("retry_policy_max_attempts=1") >= 4  # 4 activités (+ le commentaire)


def test_workflow_declare_uses_connectors_gmail():
    """Le slot connecteur doit \u00eatre d\u00e9clar\u00e9 via @uses_connectors sur la classe,
    sinon ConnectorError 'not resolved' \u00e0 l'appel gmail."""
    import worker.workflows.veille_cycle as vc
    src = Path(vc.__file__).read_text(encoding="utf-8")
    assert "@uses_connectors(gmail_connector)" in src
    assert "uses_connectors" in src.split("class VeilleStartupCycle")[0]


def test_workflow_on_behalf_of_pour_connecteur_user():
    """on_behalf_of=True : en run_as=auto, le connecteur gmail s'exécute comme
    l'utilisateur déclencheur (sinon 404 'No consumer found ... type user' avec le SA)."""
    import worker.workflows.veille_cycle as vc
    src = Path(vc.__file__).read_text(encoding="utf-8")
    assert "on_behalf_of=True" in src
    assert 'connector("gmail")' in src
