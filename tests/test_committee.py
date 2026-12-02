"""Le comité calcule le score pondéré en code et applique seuils + règles éliminatoires."""
from veille.agents.validation import Committee
from veille.llm import LLMClient
from veille.schemas import AvisContra, CritereNote, Evaluation, Idee


def _idee():
    return Idee(idee_id="ide_x", nom_provisoire="X", pitch="p", secteurs=["sante"])


def _eval(analyste, crit, note):
    return Evaluation(idee_id="ide_x", analyste=analyste, synthese="s",
                      **{crit: CritereNote(note=note, justification="j")})


def test_score_et_seuils():
    com = Committee(LLMClient())
    evals = [
        _eval("marche", "marche", 5), _eval("marche", "paiement", 5),
        _eval("concurrence", "concurrence", 4),
        _eval("reglementaire", "risques_reglementaires", 4),
        _eval("technique", "faisabilite", 4), _eval("technique", "barrieres", 3),
        _eval("financement", "financements", 4),
    ]
    v = com.run(_idee(), evals)
    assert 3.5 <= v.score <= 5
    assert v.statut == "retenue"


def test_rejet_si_score_faible():
    com = Committee(LLMClient())
    evals = [
        _eval("marche", "marche", 1), _eval("marche", "paiement", 1),
        _eval("concurrence", "concurrence", 1),
        _eval("reglementaire", "risques_reglementaires", 1),
        _eval("technique", "faisabilite", 1), _eval("technique", "barrieres", 1),
        _eval("financement", "financements", 1),
    ]
    v = com.run(_idee(), evals)
    assert v.statut == "rejetee"


def test_regle_eliminatoire_rejette_immediat():
    com = Committee(LLMClient())
    evals = [_eval("marche", "marche", 5), _eval("marche", "paiement", 5),
             _eval("concurrence", "concurrence", 5),
             _eval("reglementaire", "risques_reglementaires", 5),
             _eval("technique", "faisabilite", 5), _eval("technique", "barrieres", 5),
             _eval("financement", "financements", 5)]
    avis = AvisContra(idee_id="ide_x", raisons_echec=["marché non solvable"],
                      verdict_contra="Marché non solvable : aucune preuve du problème.")
    v = com.run(_idee(), evals, avis)
    assert v.statut == "rejetee"
    assert v.regle_eliminatoire == "regle_eliminatoire"
