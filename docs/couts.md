# Estimation des coûts par cycle

Tarifs Mistral en vigueur (vérifiés ~ déc. 2026, mistral.ai/pricing, ~1 USD = 0,92 EUR) :
`mistral-large-4` = 0,70 $ in / 2,10 $ out par 1M tokens → **0,64 € / 1,93 €** ;
`mistral-small-4` = 0,15 $ / 0,60 $ → 0,14 € / 0,55 € ; `codestral` = 0,30 $ / 0,90 $.
Coût forfaitaire par appel web_search : `COUT_WEB_SEARCH_EUR=0.01` (à ajuster selon le tarif en vigueur).

## Cycle hebdomadaire complet (30 idées générées → 10 analysées → 3 dossiers)
| Poste | Estimation | Coût |
|---|---|---|
| Veille : 7 veilleurs × ~40 signaux (small-4, ~8k tokens entrée/sortie) | ~450k tokens | ~0,90 € |
| Agrégation + génération (large-4) | ~300k tokens | ~0,60 € |
| 10 idées × 5 analystes + diable + comité (large-4) | ~1,2M tokens | ~2,40 € |
| 3 dossiers (rédaction large-4, ~15k tokens chacun) + fact-check | ~150k tokens | ~0,30 € |
| web_search / web_search_premium (analystes, vérificateur, veilleurs actu) | ~150 appels | ~1,50 € |
| Embeddings (dédup, mistral-embed) | négligeable | ~0,01 € |
| **Total cycle hebdo** | | **≈ 6 €** |

## Cycle quotidien (veille rapide) : ≈ 0,5–1 € (surtout small-4 + peu de web_search).
## Cycle mensuel : ≈ 1 € (réévaluation + revue sources).

Plafond paramétrable : `BUDGET_MAX_EUR_PAR_CYCLE` (défaut 15 €) — le cycle s'interrompt
proprement (`BudgetDepasse`) au-delà.

## Mode « économie » (`MODE_ECONOMIE=true`)
RSS + API gratuites d'abord, `web_search` uniquement en complément, débit HTTP ralenti :
cycle hebdo ≈ 1,5–2,5 € (principalement les tokens large-4 des étapes analytiques).

## Optimisations
- Tri de masse en `mistral-small-4` (déjà en place), analyse critique en `mistral-large-4`.
- Prompt caching sur les prompts système longs ; batch API pour les embeddings.
- Réduire `MAX_IDEES_ANALYSEES` (10 → 5) divise par ~2 le poste validation.
- `document_library` (RAG) pour éviter de re-générer le contexte des rapports passés.
