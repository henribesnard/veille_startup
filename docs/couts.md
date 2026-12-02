# Estimation des coûts par cycle

Hypothèses (à ajuster dans `.env`) : `COUT_1M_TOKENS_EUR=2.0`, `COUT_WEB_SEARCH_EUR=0.01`.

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
