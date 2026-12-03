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
