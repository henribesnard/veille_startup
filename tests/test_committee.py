"""Le comité calcule le score pondéré en code et applique seuils + règles éliminatoires."""
from veille.agents.validation import Committee
from veille.llm import LLMClient
from veille.schemas import AvisContra, CritereNote, Evaluation, Idee


def _idee():
    return Idee(idee_id="ide_x", nom_provisoire="X", pitch="p", secteurs=["sante"])


def _eval(analyste, crit, note):
    ev = Evaluation(idee_id="ide_x", analyste="PAS_FIABLE-NOM-LLM", synthese="s",
                    **{crit: CritereNote(note=note, justification="j")})
    ev.analyste = analyste  # posé en code, comme dans Analyst.run
    return ev


def _evals_complets(note):
    return [
        _eval("marche", "marche", note), _eval("marche", "paiement", note),
        _eval("concurrence", "concurrence", note),
        _eval("reglementaire", "risques_reglementaires", note),
        _eval("technique", "faisabilite", note), _eval("technique", "barrieres", note),
        _eval("financement", "financements", note),
        _eval("probleme_timing", "probleme", note),
        _eval("probleme_timing", "timing", note),
        _eval("probleme_timing", "adequation_petit_fondateur", note),
    ]


def test_score_et_seuils():
    com = Committee(LLMClient())
    v = com.run(_idee(), _evals_complets(4))
    assert 3.5 <= v.score <= 5
    assert v.statut == "retenue"


def test_rejet_si_score_faible():
    com = Committee(LLMClient())
    v = com.run(_idee(), _evals_complets(1))
    assert v.statut == "rejetee"


def test_probleme_note_0_fait_chuter():
    com = Committee(LLMClient())
    evals = _evals_complets(3)
    evals[7] = _eval("probleme_timing", "probleme", 0)  # problème non prouvé
    v = com.run(_idee(), evals)
    # score = 3*0.85 + 0*0.15 = 2.55 -> à surveiller, jamais retenu avec un 0 sur le problème
    assert v.score == 2.55
    assert v.statut == "a_surveiller"
    assert v.notes["probleme"].note == 0


def test_critere_manquant_donnees_insuffisantes():
    com = Committee(LLMClient())
    evals = _evals_complets(5)[:-1]  # adequation_petit_fondateur manquante
    v = com.run(_idee(), evals)
    assert v.statut == "donnees_insuffisantes"
    assert v.statut != "retenue"


def test_regle_eliminatoire_structuree_rejette_immediat():
    com = Committee(LLMClient())
    evals = _evals_complets(5)
    avis = AvisContra(idee_id="ide_x", raisons_echec=["marché non solvable"],
                      verdict_contra="texte libre sans mot-clé précis",
                      regles_eliminatoires_declenchees=["aucune_preuve_du_probleme"])
    v = com.run(_idee(), evals, avis)
    assert v.statut == "rejetee"
    assert v.regle_eliminatoire == "aucune_preuve_du_probleme"


def test_analyste_attribue_en_code_pas_par_llm():
    from veille.agents.validation import AnalysteMarche
    a = AnalysteMarche.__new__(AnalysteMarche)
    assert a.analyste_id == "marche"  # la classe porte l'id, le LLM ne peut pas l'écraser
