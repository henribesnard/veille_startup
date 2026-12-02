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
