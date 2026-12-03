"""Couche LLM unifiée.

Modes (VEILLE_LLM_MODE) :
- "agents" (défaut) : SDK Agents actuel `mistralai-agents` (agents.Agent + sessions).
  En production, les handoffs entre agents sont réalisés par subagents qui rendent
  la main au parent (pattern documenté docs.mistral.ai/studio/agents).
- "chat" : fallback via mistralai chat completions avec sortie structurée JSON schema.
- "stub" : mode test sans clé API (réponses déterministes simulées).

Chaque appel est comptabilisé (tokens, appels web_search) dans le suivi de budget.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, TypeVar

from pydantic import BaseModel

from .config import ensure_mistral_key, get_settings

T = TypeVar("T", bound=BaseModel)


@dataclass
class Usage:
    tokens_entree: int = 0
    tokens_sortie: int = 0
    appels_web_search: int = 0

    def add_tokens(self, e: int, s: int) -> None:
        self.tokens_entree += e
        self.tokens_sortie += s

    def cout_eur(self) -> float:
        s = get_settings()
        return (self.tokens_entree / 1_000_000 * s.cout_1m_tokens_entree_eur
                + self.tokens_sortie / 1_000_000 * s.cout_1m_tokens_sortie_eur
                + self.appels_web_search * s.cout_web_search_eur)




def _chat_complete_avec_retry(client, model: str, messages: list, response_format: dict | None = None,
                              max_essais: int = 4) -> Any:
    """Retry avec backoff sur les erreurs transitoires de l'API (429, 5xx, Cloudflare 520) :
    un 520 ne doit pas tuer un cycle de 70 min."""
    import time
    for essai in range(max_essais):
        try:
            kw: dict[str, Any] = {"model": model, "messages": messages}
            if response_format is not None:
                kw["response_format"] = response_format
            return client.chat.complete(**kw)
        except Exception as e:
            msg = str(e)
            cls = type(e).__name__.lower()
            transitoire = (any(t in msg for t in ("429", "500", "502", "503", "504", "520", "529"))
                           or "rate" in msg.lower()
                           or "timeout" in cls or "transporterror" in cls or "connecterror" in cls)
            if not transitoire or essai == max_essais - 1:
                raise
            time.sleep(min(60.0, 5.0 * 2 ** essai))
    raise RuntimeError("jamais atteint")


class BudgetDepasse(Exception):
    pass


@dataclass
class LLMClient:
    usage: Usage = field(default_factory=Usage)

    def complete_structured(self, system: str, user: str, schema: type[T], model: str | None = None, avec_web: bool = True) -> T:
        ensure_mistral_key()
        s = get_settings()
        mode = s.veille_llm_mode
        model = model or s.model_analyse
        if mode == "stub":
            return _stub_complete(schema)
        if mode == "agents":
            return self._complete_agents(system, user, schema, model, avec_web=avec_web)
        return self._complete_chat(system, user, schema, model)

    def complete_text(self, system: str, user: str, model: str | None = None) -> str:
        ensure_mistral_key()
        s = get_settings()
        mode = s.veille_llm_mode
        model = model or s.model_analyse
        if mode == "stub":
            return "[mode stub] réponse simulée."
        if mode == "agents":
            import asyncio
            from mistralai import agents
            from .agents.tools import outils_web_pour_agents, lier_usage
            lier_usage(self.usage)
            agent = agents.Agent(model=model, instructions=system, tools=outils_web_pour_agents())
            result = asyncio.run(agent.run(user))
            txt = getattr(result, "text", str(result))
            u = getattr(result, "usage", None)
            if u is not None:
                self.usage.add_tokens(getattr(u, "prompt_tokens", 0) or 0,
                                      getattr(u, "completion_tokens", 0) or 0)
            else:
                self.usage.add_tokens(0, len(txt.split()))
            return txt
        from mistralai.client import Mistral
        client = Mistral(api_key=s.mistral_api_key, timeout_ms=600_000)
        res = _chat_complete_avec_retry(client, model, [
            {"role": "system", "content": system}, {"role": "user", "content": user}])
        msg = res.choices[0].message.content
        if res.usage:
            self.usage.add_tokens(res.usage.prompt_tokens, res.usage.completion_tokens)
        return _content_to_str(msg)

    def embed(self, texts: list[str]) -> list[list[float]]:
        ensure_mistral_key()
        s = get_settings()
        if s.veille_llm_mode == "stub":
            return [_stub_embed(t, s.embedding_dim) for t in texts]
        from mistralai.client import Mistral
        client = Mistral(api_key=s.mistral_api_key, timeout_ms=600_000)
        res = client.embeddings.create(model=s.model_embed, inputs=texts)
        return [d.embedding for d in res.data]

    def _complete_agents(self, system: str, user: str, schema: type[T], model: str,
                         avec_web: bool = True) -> T:
        import asyncio
        from mistralai import agents
        from .agents.tools import outils_web_pour_agents, lier_usage
        kwargs = {"model": model,
                  "instructions": system + "\nRéponds UNIQUEMENT en JSON conforme au schéma demandé."}
        if avec_web:
            lier_usage(self.usage)
            kwargs["tools"] = outils_web_pour_agents()
        agent = agents.Agent(**kwargs)
        result = asyncio.run(agent.run(user + "\n\nRéponds en JSON strict."))
        txt = getattr(result, "text", str(result))
        u = getattr(result, "usage", None)
        if u is not None:
            self.usage.add_tokens(getattr(u, "prompt_tokens", 0) or 0,
                                  getattr(u, "completion_tokens", 0) or 0)
        return schema.model_validate_json(_extract_json(txt))

    def _complete_chat(self, system: str, user: str, schema: type[T], model: str) -> T:
        from mistralai.client import Mistral
        from pydantic import ValidationError
        s = get_settings()
        client = Mistral(api_key=s.mistral_api_key, timeout_ms=600_000)
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        rf = {"type": "json_schema", "json_schema": {
            "name": schema.__name__, "schema": schema.model_json_schema(), "strict": True}}
        # retry aussi sur JSON tronqué/invalide (réponse coupée par max_tokens ou 520 tronqué)
        dernier: Exception | None = None
        for _ in range(3):
            res = _chat_complete_avec_retry(client, model, messages, response_format=rf)
            if res.usage:
                self.usage.add_tokens(res.usage.prompt_tokens, res.usage.completion_tokens)
            try:
                return schema.model_validate_json(_extract_json(_content_to_str(res.choices[0].message.content)))
            except (ValidationError, ValueError) as e:
                dernier = e
        raise dernier  # type: ignore[misc]


def _content_to_str(content: Any) -> str:
    """Le contenu d'un message peut \u00eatre une liste de chunks (ThinkChunk, TextChunk, etc.)
    selon le mod\u00e8le : on concat\u00e8ne le texte des chunks texte."""
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    parts: list[str] = []
    for chunk in content:
        text = getattr(chunk, "text", None)
        if isinstance(text, str) and text:
            parts.append(text)
    return "".join(parts)


def _extract_json(txt: str) -> str:
    start = txt.find("{")
    end = txt.rfind("}")
    if start == -1 or end == -1:
        raise ValueError(f"Pas de JSON dans la réponse: {txt[:200]}")
    return txt[start:end + 1]


def _stub_embed(text: str, dim: int) -> list[float]:
    """Embedding déterministe de test (hash de mots) — similarité lexicale grossière."""
    import hashlib
    vec = [0.0] * dim
    for w in text.lower().split():
        h = int(hashlib.md5(w.encode()).hexdigest(), 16)
        vec[h % dim] += 1.0
    n = sum(v * v for v in vec) ** 0.5 or 1.0
    return [v / n for v in vec]


def _stub_complete(schema: type[T]) -> T:
    """Réponse stub pour tests/démo hors-ligne. Les listes de modèles produisent 2 items
    simulés pour que la démo traverse tout le pipeline jusqu'au dossier et au rapport."""
    import typing
    data: dict[str, Any] = {}
    for name, f in schema.model_fields.items():
        ann = f.annotation
        origin = getattr(ann, "__origin__", None)
        if origin in (list, typing.Union) or ann is list:
            args = getattr(ann, "__args__", ())
            elem = next((a for a in args if isinstance(a, type) and issubclass(a, BaseModel)), None)
            if elem is not None:
                data[name] = [_stub_complete(elem) for _ in range(2)]  # 2 items simulés
            else:
                data[name] = []
        elif ann is int:
            data[name] = 4
        elif ann is float:
            data[name] = 3.8
        elif ann is bool:
            data[name] = False
        elif ann is str:
            data[name] = f"stub-{name}"
        elif ann is dict:
            data[name] = {}
        elif origin is typing.Union:
            non_none = next((a for a in args if a is not type(None)), None)
            data[name] = 4 if non_none is int else (f"stub-{name}" if non_none is str else None)
        else:
            data[name] = None
    try:
        return schema.model_validate(data)
    except Exception:
        # repli : on applique les default_factory (dates, etc.) pour les champs invalides
        for name, f in schema.model_fields.items():
            if f.default_factory is not None:
                try:
                    schema.model_validate({**data, name: f.default_factory()})
                except Exception:
                    pass
                data[name] = f.default_factory()
        return schema.model_construct(**data)
