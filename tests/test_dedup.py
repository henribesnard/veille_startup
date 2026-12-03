"""Le dédoublonneur doit marquer un doublon sémantique (similarité vectorielle >= 0.85)."""
from veille import db
from veille.agents.analysis import Deduplicator
from veille.llm import LLMClient
from veille.schemas import Idee


def _idee(idee_id, pitch):
    return Idee(idee_id=idee_id, nom_provisoire="Test", pitch=pitch,
                secteurs=["saas"], technique_generation="X pour Y")


def test_doublon_detecte(engine):
    session = db.get_session(engine)
    dedup = Deduplicator(LLMClient())
    i1 = _idee("ide_a", "Un outil de facturation automatique pour les comptables en France")
    i2 = _idee("ide_b", "Un outil de facturation automatique pour les comptables en France vraiment")
    i3 = _idee("ide_c", "Une plateforme de mise en relation entre coachs sportifs et clients")
    out = dedup.run(session, [i1, i2, i3])
    ids = {i.idee_id: i.statut for i in [i1, i2, i3]}
    assert ids["ide_a"] == "generee"
    assert ids["ide_b"] == "doublon" and i2.doublon_de == "ide_a"
    assert ids["ide_c"] == "generee"
    assert len(out) == 2
