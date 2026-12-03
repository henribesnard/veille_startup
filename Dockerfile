# Auto-hébergement du worker/scheduler (optionnel — Studio n'en a pas besoin :
# `mistral workflows deploy` build le worker depuis le dépôt sans Dockerfile).
FROM python:3.12-slim

WORKDIR /app

# deps système minimales
RUN apt-get update && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# package veille + projet Studio
COPY veille ./veille
COPY config ./config
COPY prompts ./prompts
COPY schemas ./schemas
COPY studio ./studio

# En worker managé, le harness agents (stream) renvoie 400 avec le token de
# service account : on utilise le mode chat (completions + JSON schema).
# La document_library (beta.libraries) exige un user id que le token SA du worker
# ne fournit pas (401 "User id is required") : mémoire du worker en SQLite fichier
# (process longue durée, partagé entre activités), pas via StudioMemory.
ENV PYTHONUNBUFFERED=1 \
    VEILLE_LLM_MODE=chat \
    DATABASE_URL=sqlite:////tmp/veille.db

# Par défaut : worker Workflows (déployable aussi sur Mistral Cloud via le dépôt GitHub).
# Variantes :
#   docker run ... veille python -m veille.pipeline.scheduler   (APScheduler local)
#   docker run ... veille python -m veille.cli hebdomadaire
CMD ["python", "-m", "studio.apps.worker.src.worker.entrypoints.worker"]
