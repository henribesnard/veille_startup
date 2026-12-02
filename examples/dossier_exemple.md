# Exemple de dossier (cycle de démonstration)

> **Note** : ce dossier est un exemple illustratif du format de sortie attendu (18 sections).
> Pour produire un dossier réel à partir de sources vivantes : `python -m veille.cli hebdomadaire`
> (avec `MISTRAL_API_KEY` renseigné). Chaque chiffre ci-dessous est présenté avec sa source
> ou marqué *(estimation)* — c'est le standard exigé du rédacteur + vérificateur.

---

# FacturoConform — dossier d'idée n° ide_7f3a9c

## 1. Nom provisoire et pitch
**FacturoConform** — « La conformité à la facturation électronique obligatoire en France, en 3 clics, pour les PME et indépendants. »

## 2. Le problème
À partir du 1er septembre 2026, toutes les entreprises françaises devront émettre et recevoir leurs factures au format électronique structuré via une plateforme agréée (ordonnance n° 2021-1190, décret d'application). Beaucoup de PME n'ont aucune compétence interne sur le sujet.
- Preuve réglementaire : obligation d'entrée en vigueur progressive (2026 pour les grandes entreprises et toutes les entreprises pour la réception ; 2026-2027 pour l'émission selon taille) — source : https://www.economie.gouv.fr/cedef/facturation-electronique (consulté lors du cycle).
- Douleur exprimée : « on a 6 mois et personne ne sait quoi faire » (extrait < 15 mots, forum r/vosfinances, date du cycle).

## 3. La solution
Un assistant qui (a) diagnostique le niveau de maturité, (b) choisit la plateforme agréée adaptée, (c) pilote la migration des fournisseurs/clients, (d) archive probante. 10× plus rapide qu'un cabinet comptable traditionnel pour une PME.

## 4. Pourquoi maintenant
Fenêtre réglementaire 2026-2027 + sortie de la liste des plateformes agréées par la DGFiP. Aucun outil français "tout-en-un" petit-fondateur identifié lors de l'analyse concurrence du cycle.

## 5. Clients cibles
- Persona : dirigeant de PME 10-250 salariés, non-expert, décideur = payeur.
- Early adopters : experts-comptables indépendants cherchant un outil pour leurs clients.

## 6. Marché (bottom-up)
- ~4,0 millions d'entreprises en France (estimation : SIRENE, nombre d'établissements actifs, INSEE, date du cycle).
- Segment adressable (PME 10-250 salariés) : ~230 000 entreprises (estimation : répartition SIRENE par tranche d'effectifs).
- SOM année 1 : 2 000 clients × 49 €/mois = ~1,2 M€ ARR (estimation).

## 7. Concurrence
| Acteur | Zone | Offre | Forces | Faiblesses |
|---|---|---|---|---|
| Pennylane / Qonto (modules) | FR | intégré à la banque/compta | distribution | pas de pilotage conformité |
| Cegid / Sage | FR | ERP | robustesse | prix, complexité PME |
| Plateformes agréées (PDP) | FR | transport uniquement | conformité native | pas d'accompagnement |

## 8. Modèle économique
SaaS 49 €/mois (PME) à 199 €/mois (multi-établissements) ; marge brute ~80 % (estimation). LTV/CAC estimés : LTV ~1 800 €, CAC ~350 € via partenariats experts-comptables (estimation).

## 9. Stratégie d'acquisition
Partenariats avec 50 cabinets d'expertise comptable régionaux (canal trust) ; premiers 10 clients via prospection directe dans 2 régions pilotes ; landing + démo en 15 min.

## 10. Produit et technique
MVP : diagnostic + choix PDP + checklist migration, en 8 semaines, 1 dev full-stack (estimation : stack Python/FastAPI + React, hébergement FR, coût ~15 k€ de dev interne). Briques : API PDP (publiques), référentiel DGFiP. Risque : évolution du calendrier réglementaire.

## 11. Cadre juridique et réglementaire
RGPD (données de facturation = données à caractère personnel) ; hébergement UE ; pas d'agrément requis pour un outil d'accompagnement (contrairement aux PDP). AI Act : non applicable si pas d'IA au sens du règlement (à vérifier si scoring fournisseurs ajouté). Statut conseillé : SAS.

## 12. Équipe nécessaire
1 cofondateur produit/compliance + 1 cofondateur technique ; premier recrutement : chargé de partenariats cabinets.

## 13. Financement (18 mois)
Besoins ~350 k€ (estimation). Aides : Bourse French Tech Émergence (Bpifrance, jusqu'à 30 k€), i-Nov (jusqu'à ~500 k€ subvention+avance, concours annuel), CIR. Fonds : pre-seed FR (Kima, Frst...) — montants indicatifs non vérifiés lors du cycle si non sourcés.

## 14. Risques et avocat du diable
- Risque : le calendrier peut être repoussé (déjà arrivé) → mitiger par un produit utile même sans obligation (archivage probant).
- Post-mortems de startups compliance B2B PME : échec quand vente top-down sans sponsor métier → vendre bottom-up.
- Dépendance au calendrier réglementaire (risque réel, documenté).

## 15. Plan d'action 90 jours
- Sem. 1-2 : 15 interviews dirigeants PME (guide de 10 questions : qui gère la facturation aujourd'hui ? quel outil ? quel budget ?).
- Sem. 3-4 : landing page + 20 démos ; test de prix (49 € vs 79 €).
- Sem. 5-8 : MVP diagnostic + choix PDP ; 5 pilotes gratuits contre témoignage.
- Sem. 9-12 : itération, premiers clients payants, dossier Bourse French Tech.

## 16. Indicateurs de validation
- ≥ 10 interviews avec douleur exprimée spontanément → go MVP.
- ≥ 30 % de conversion démo → pilote payant (seuil go).
- ≥ 5 pilotes payants à 49 €/mois à J90 → no-go sinon pivot.

## 17. Score détaillé et verdict
Score pondéré : **3,8/5** → **Retenue** (seuil ≥ 3,5). Détail : problème 4, marché 4, paiement 4, timing 5, concurrence 3, faisabilité 4, barrières 3, financements 4, risques réglementaires 4, adéquation petit fondateur 4.

## 18. Sources
- Ordonnance n° 2021-1190 et décrets d'application — Légifrance (URL cycle).
- Calendrier facturation électronique — economie.gouv.fr/cedef (URL cycle).
- Nombre d'entreprises — INSEE SIRENE (api.insee.fr, date cycle).
