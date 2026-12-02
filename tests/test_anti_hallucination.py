"""Test anti-hallucination : le vérificateur doit rejeter un dossier contenant
un chiffre non sourcé, et accepter un dossier correctement sourcé."""
from veille.agents.production import FactChecker, detecter_affirmations_non_sourcedees

DOSSIER_NON_SOURCE = """# Dossier
## Le problème
Le marché de la conformité vaut 4,2 milliards d'euros en France.
Il y a 850 000 PME concernées.
"""

DOSSIER_SOURCE = """# Dossier
## Le problème
Le marché de la conformité vaut 4,2 milliards d'euros en France
(source : https://www.insee.fr/fr/statistiques/123456, consulté le 2026-01-10).
Il y a 850 000 PME concernées (estimation : nombre d'entreprises SIRENE, code NAF 70.22, méthode : filtrage INSEE).
"""


def test_detecte_chiffre_non_source():
    suspects = detecter_affirmations_non_sourcedees(DOSSIER_NON_SOURCE)
    assert len(suspects) >= 2


def test_verificateur_rejete_dossier_non_source():
    rapport = FactChecker().verifier(DOSSIER_NON_SOURCE)
    assert rapport.ok is False
    assert rapport.claims_non_sourcedes
    assert rapport.corrections


def test_verificateur_accepte_dossier_source():
    rapport = FactChecker().verifier(DOSSIER_SOURCE)
    assert rapport.ok is True, rapport.claims_non_sourcedes
