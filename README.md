# veille_startup — armée multi-agents de veille stratégique (écosystème Mistral)

Système autonome qui **surveille** des dizaines de sources FR/UE, **détecte** signaux faibles
et convergences, **génère** des idées de startups, **filtre** sans complaisance (viabilité France)
et **rédige** des dossiers complets (18 sections) prêts pour un fondateur.

Documentation officielle consultée : [docs.mistral.ai](https://docs.mistral.ai) (SDK Agents
`mistralai-agents`, subagents/handoffs, connecteurs `web_search`, `web_search_premium`,
`code_interpreter`, `document_library`, MCP personnalisés ; modèles `mistral-large-4`,
`mistral-small-4`, `magistral-medium`, `codestral`, `mistral-embed`).

## Architecture (5 niveaux, 21 agents)

```mermaid
flowchart LR
    O[Orchestrateur] --> V[7 veilleurs] --> S[(signaux)] --> A[Agrégateur] --> G[Générateur] --> D[Dédoublonneur pgvector]
    D --> AN[5 analystes parallèles] --> DV[Avocat du diable] --> C[Comité score pondéré] -->|retenue| R[Rédacteur] --> F[Fact-checker] --> E[Éditeur rapport]
```

Voir [docs/architecture.md](docs/architecture.md) pour le schéma complet et les handoffs.

## Démarrage rapide

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # MISTRAL_API_KEY=...
python -m pytest tests/ -q  # 13 tests (schémas, anti-hallucination, dédup, comité)
python -m veille.cli demo   # cycle de démo sans clé API (mode stub)
python -m veille.cli hebdomadaire   # cycle complet réel
python -m veille.pipeline.scheduler # planification : quotidien 7h, hebdo lundi 8h, mensuel 1er 9h
```

## Structure

```
veille/
  agents/        # 21 agents (orchestrateur, 7 veilleurs, agrégateur, générateur, dédup,
                 # 5 analystes, avocat du diable, comité, rédacteur, vérificateur, éditeur)
  sources/       # registre + fetchers API/RSS (HN, Reddit, GitHub, Product Hunt, arXiv,
                 # OpenAlex, Semantic Scholar, HAL, HF, INSEE, data.gouv, EUR-Lex,
                 # Légifrance/JORF, CORDIS, TED, Eurostat) — robots.txt respecté, RGPD
  tools/mcp/     # 4 serveurs MCP personnalisés (stdio) + config exemple
  pipeline/      # cycles quotidien/hebdo/mensuel + APScheduler
  llm.py         # couche LLM : SDK Agents (défaut) | chat structuré (fallback) | stub (tests)
  db.py          # PostgreSQL+pgvector (prod) ou SQLite (v1), dédup vectorielle
  schemas.py     # modèles Pydantic des signaux/idées/évaluations/verdicts/dossiers
config/          # settings.yaml (grille de notation, seuils, cycles) + sources.yaml (30+ sources)
prompts/         # prompt système complet de chaque agent (21 fichiers)
schemas/         # schémas JSON équivalents
tests/           # conformité schémas + test anti-hallucination + dédup + comité
docs/            # architecture, déploiement (local/VPS/GitHub Actions/Studio), coûts
examples/        # dossier complet (18 sections), rapport hebdo, CSV récapitulatif
```

## Grille de notation (comité)

10 critères pondérés (problème 15 %, marché FR 15 %, paiement 15 %, timing 10 %, concurrence 10 %,
faisabilité 10 %, barrières 10 %, financements 5 %, risques réglementaires 5 % inversée,
adéquation < 3 fondateurs 5 %) + 5 règles éliminatoires. Seuils : **≥ 3,5 Retenue**, **2,5–3,5 À
surveiller**, **< 2,5 Rejetée**. Le score est calculé en code (traçable), pas par le LLM.

## Budget & mode économie

`BUDGET_MAX_EUR_PAR_CYCLE` (défaut 15 €) avec arrêt propre au dépassement ; `MODE_ECONOMIE=true`
privilégie RSS/API gratuites. Estimation : ~6 €/cycle hebdo, ~0,5–1 €/jour, ~1,5–2,5 €/cycle hebdo
en mode économie (détails : [docs/couts.md](docs/couts.md)).

## Conformité
API officielles et flux RSS uniquement, `robots.txt` respecté, aucune donnée personnelle,
RGPD. Voir [docs/deploiement.md](docs/deploiement.md).

## Rapport par e-mail tous les 3 jours (§3)

`python -m veille.cli envoyer-rapport [--dry-run]` : envoi SMTP (Gmail, mot de passe
 d'application) à `RAPPORT_DESTINATAIRES`, corps HTML + texte, pièces jointes = dossiers
 des idées retenues depuis le dernier envoi. Cadence : déclenchement quotidien à 8h
 (heure de Paris), envoi effectif seulement si ≥ 3 jours depuis le dernier envoi réussi
 (table `envois_rapport`) ; un cycle complet est lancé avant l'envoi si nécessaire.
 `--dry-run` écrit le `.eml` dans `outputs/emails/` sans envoyer. 3 tentatives en cas d'échec.

## Vérification des sources

`python -m veille.cli check-sources` : état OK / VIDE / ERREUR de chaque source du registre
avec nombre d'items et message d'erreur (aucun échec masqué).
