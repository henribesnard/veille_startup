# Guide de déploiement

## 1. Local (développement)
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # renseigner MISTRAL_API_KEY
python -m veille.cli demo            # cycle de démo en mode stub (sans clé)
python -m veille.cli quotidien       # veille rapide réelle
python -m veille.cli hebdomadaire    # cycle complet
python -m pytest tests/ -q           # tests
```

## 2. Serveur / VPS (production légère)
```bash
# Postgres + pgvector
sudo apt install postgresql postgresql-16-pgvector   # ou image docker postgres+pgvector
createdb veille
# .env : DATABASE_URL=postgresql+psycopg2://veille:***@localhost:5432/veille
# Planificateur en service systemd
```
Service systemd `veille-scheduler.service` :
```ini
[Unit]
Description=veille_startup scheduler
After=network.target
[Service]
WorkingDirectory=/opt/veille_startup
EnvironmentFile=/opt/veille_startup/.env
ExecStart=/opt/veille_startup/.venv/bin/python -m veille.pipeline.scheduler
Restart=always
[Install]
WantedBy=multi-user.target
```
Alternative sans systemd : `cron` — `0 7 * * *`, `0 8 * * 1`, `0 9 1 * *` avec `python -m veille.cli ...`.

## 3. GitHub Actions (zéro serveur)
`.github/workflows/veille.yml` : `schedule: cron` (quotidien `0 6 * * *`, hebdo `0 7 * * 1`),
étapes : checkout → setup-python → pip install → `python -m veille.cli hebdomadaire`,
artefacts : `outputs/` (dossiers + rapports), commit automatique du CSV récapitulatif sur une branche `donnees`.

## 4. Cloud Mistral (option)
Les agents peuvent être déployés via Studio (Agents managés) ou `mistral agents deploy` ;
les MCP personnalisés tournent en local/stdio (voir `veille/tools/mcp/mcp_config.example.json`).

## Conformité
Accès par API officielles et RSS uniquement, respect de `robots.txt` pour les pages web,
User-Agent identifiable, aucune donnée personnelle collectée, conforme RGPD.

## Base PostgreSQL persistante (obligatoire en GitHub Actions)

La base SQLite d'un runner GitHub Actions est perdue à chaque exécution (pas de mémoire,
pas de dédup). En production, utilisez une base **PostgreSQL + pgvector persistante** :

1. Créez un projet gratuit sur **Neon** (neon.tech) ou **Supabase** (supabase.com).
2. Activez l'extension `pgvector` (Neon : déjà dispo via `CREATE EXTENSION vector;` — le code
   la crée automatiquement via pgvector si besoin).
3. Copiez la chaîne de connexion (`postgresql://user:password@host/db?sslmode=require`).
4. Dans GitHub : **Settings → Secrets and variables → Actions → New repository secret** :
   nommez-la `DATABASE_URL` et collez la chaîne de connexion.

En local, `DATABASE_URL=sqlite:///./veille.db` suffit pour la v1.

## Secrets GitHub Actions requis

| Secret | Où l'obtenir |
|---|---|
| `MISTRAL_API_KEY` | console.mistral.ai → API keys |
| `DATABASE_URL` | Neon / Supabase (chaîne de connexion Postgres) |
| `SMTP_HOST` / `SMTP_PORT` | smtp.gmail.com / 587 (ou service transactionnel) |
| `SMTP_USER` / `SMTP_PASSWORD` | compte Gmail + **mot de passe d'application** (validation en 2 étapes requise : compte Google → Sécurité → Mots de passe des applications) |
| `RAPPORT_DESTINATAIRES` | liste d'e-mails séparés par des virgules |
| `PISTE_CLIENT_ID` / `PISTE_CLIENT_SECRET` (optionnel) | PISTE (api.gouv.fr) pour l'API Légifrance officielle |

## 5. Docker (auto-hébergement optionnel)

Inutile pour Studio (`mistral workflows deploy` construit le worker depuis le dépôt GitHub,
sans Dockerfile). Utile pour faire tourner le worker ou le planificateur sur ton propre VPS :

```bash
docker build -t veille-startup .
# worker Workflows (par défaut) :
docker run --env-file .env veille-startup
# ou planificateur autonome :
docker run --env-file .env veille-startup python -m veille.pipeline.scheduler
# ou un cycle à la main :
docker run --env-file .env veille-startup python -m veille.cli hebdomadaire
```
