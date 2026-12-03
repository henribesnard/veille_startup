# Déploiement dans Mistral Studio (Workflows)

Le workflow `veille-startup-cycle` s'exécute dans **Studio** (liste Workflows), sans clé API
ni SMTP en dur : la clé du workspace est utilisée automatiquement, et l'envoi du rapport
passe par ton **connecteur Gmail** ajouté dans les connecteurs du workspace.

## Déployer (une fois)

```bash
# 1. CLI Mistral connectée au workspace (crée le projet Studio à la racine du dépôt)
mistral login            # ou MISTRAL_API_KEY de l'workspace
cd studio
# le scaffold (mistral.json, apps/worker) est déjà dans ce dossier ; installer :
uv sync --project apps/worker 2>/dev/null || pip install -e apps/worker

# 2. Test local du worker
mistral dev              # depuis studio/ — enregistre le workflow et exécute les runs

# 3. Déployer sur Mistral Cloud (le workflow apparaît dans Studio → Workflows)
#    (push le dépôt sur GitHub d'abord : Mistral Cloud build le worker depuis le repo)
mistral workflows deploy
```

Alternative 100 % UI : Studio → Workflows → créer depuis le dépôt GitHub (le worker est
découvert automatiquement via `apps/worker/src/worker/entrypoints/worker.py`).

## Schedules (créés dans Studio, ou via le script)

```bash
python studio/scripts/create_schedules.py   # crée les 4 schedules ci-dessous
```

| Schedule | Cron (UTC) | Rôle | Heure Paris (hiver) |
|---|---|---|---|
| veille-quotidienne | `0 6 * * *` | veille rapide | 7h |
| cycle-hebdomadaire | `0 6 * * 1` | cycle complet (idées + dossiers) | lundi 7h |
| cycle-mensuel | `0 8 1 * *` | réévaluation « à surveiller » | 1er, 9h |
| envoi-rapport | `0 7 * * *` | rapport par e-mail (connecteur Gmail) | 8h — la cadence réelle de **3 jours** est appliquée en code (table `envois_rapport`), jamais via `*/3` |

Exécution manuelle : Studio → Workflows → `veille-startup-cycle` → Start, avec
`{"type_cycle": "hebdomadaire"}` (ou `rapport`).

## Variables d'environnement du worker (Studio → Secrets, pas dans le dépôt)

`DATABASE_URL` (PostgreSQL + pgvector persistant, ex. Neon/Supabase — obligatoire pour la
mémoire et le dédup), `RAPPORT_DESTINATAIRES`, et optionnels `PISTE_CLIENT_ID/SECRET`,
`REDDIT_CLIENT_ID/SECRET`, `GITHUB_TOKEN`, `PRODUCTHUNT_TOKEN`, `INSEE_TOKEN`,
`BUDGET_MAX_EUR_PAR_CYCLE`, `MODE_ECONOMIE`.

## Connecteur Gmail

Le slot `connector("Gmail")` est déclaré dans
`studio/apps/worker/src/worker/workflows/veille_cycle.py` ; l'activité `envoi-rapport-gmail`
récupère un `ToolCallClient` injecté et appelle `gmail.send` (repli `gmail.compose`).
Dans Studio : Connectors → vérifier que **Gmail** est connecté au compte voulu, et
pré-autoriser l'envoi ("Always allow" pour les tâches planifiées).
