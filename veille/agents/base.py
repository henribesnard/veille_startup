"""Classe de base des agents : charge son prompt système depuis prompts/, appelle le LLM
avec sortie structurée et valide contre le schéma Pydantic."""
from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel

from ..config import ROOT, get_settings
from ..llm import LLMClient

PROMPTS_DIR = ROOT / "prompts"


class AgentBase:
    name: str = "agent"
    prompt_file: str = ""
    default_model_role: str = "analyse"  # analyse | tri | raisonnement

    def __init__(self, llm: LLMClient | None = None):
        self.llm = llm or LLMClient()

    @property
    def system_prompt(self) -> str:
        return (PROMPTS_DIR / self.prompt_file).read_text(encoding="utf-8")

    def model(self) -> str:
        s = get_settings()
        return {"analyse": s.model_analyse, "tri": s.model_tri,
                "raisonnement": s.model_raisonnement, "code": s.model_code}[self.default_model_role]

    def structured(self, user: str, schema: type[BaseModel], model: str | None = None):
        return self.llm.complete_structured(self.system_prompt, user, schema, model or self.model())

    def text(self, user: str, model: str | None = None) -> str:
        return self.llm.complete_text(self.system_prompt, user, model or self.model())
