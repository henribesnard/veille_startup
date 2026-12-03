"""Configuration : variables d'environnement (pydantic-settings) + fichiers YAML de config/."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent


def ensure_mistral_key() -> None:
    """En environnement managé (worker Studio), la clé est montée en fichier de token de
    service account (rotatif) : on le relit à CHAQUE appel pour suivre les rotations."""
    import os
    for path in ("/var/run/cr/tokens/mistral", "/var/run/secrets/mistral/api_key"):
        try:
            tok = Path(path).read_text(encoding="utf-8").strip()
            if tok:
                os.environ["MISTRAL_API_KEY"] = tok
                gs = globals().get("get_settings")
                if gs is not None:
                    gs.cache_clear()
                return
        except OSError:
            continue


_ensure_mistral_key = ensure_mistral_key
_ensure_mistral_key()


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", env_file_encoding="utf-8", extra="ignore")

    mistral_api_key: str = ""
    veille_llm_mode: str = Field(default="agents", description="agents | chat | stub")

    database_url: str = "sqlite:///./veille.db"
    studio_library_id: str = ""  # si renseigné, mémoire 100 % Studio (document_library)
    embedding_dim: int = 1024

    model_analyse: str = "mistral-large-latest"
    model_raisonnement: str = "mistral-large-latest"
    model_tri: str = "mistral-small-latest"
    model_code: str = "codestral"
    model_embed: str = "mistral-embed"

    budget_max_eur_par_cycle: float = 15.0
    mode_economie: bool = False
    # Tarifs Mistral en vigueur (mistral.ai/pricing, ~1 USD = 0.92 EUR) :
    # mistral-large-4 = 0.70 $ in / 2.10 $ out par 1M tokens -> ~0.64 / 1.93 EUR
    cout_web_search_eur: float = 0.01
    cout_1m_tokens_eur: float = 2.0  # conservé pour compatibilité
    cout_1m_tokens_entree_eur: float = 0.64
    cout_1m_tokens_sortie_eur: float = 1.93
    max_web_search_economie: int = 30  # plafond d'appels web_search en mode économie

    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    rapport_destinataires: str = ""

    piste_client_id: str = ""
    piste_client_secret: str = ""

    max_idees_generees: int = 30
    max_idees_analysees: int = 10
    max_dossiers_par_cycle: int = 3
    secteurs_prioritaires: str = ""
    secteurs_exclus: str = ""

    reddit_client_id: str = ""
    reddit_client_secret: str = ""
    reddit_user_agent: str = "veille_startup/1.0"
    github_token: str = ""
    producthunt_token: str = ""
    insee_token: str = ""

    user_agent: str = "veille_startup/1.0 (contact: admin@example.local)"
    outputs_dir: str = "outputs"

    @property
    def secteurs_prio(self) -> list[str]:
        return [s.strip() for s in self.secteurs_prioritaires.split(",") if s.strip()]

    @property
    def secteurs_exclus_list(self) -> list[str]:
        return [s.strip() for s in self.secteurs_exclus.split(",") if s.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


def load_yaml(rel: str) -> dict:
    with open(ROOT / rel, encoding="utf-8") as f:
        return yaml.safe_load(f)


def get_sources_registry() -> list[dict]:
    return load_yaml("config/sources.yaml")["sources"]


def get_settings_yaml() -> dict:
    return load_yaml("config/settings.yaml")
