"""Mémoire 100 % Mistral Studio (sans DATABASE_URL externe).

Quand DATABASE_URL est vide ou vaut "studio", la persistance passe par la
**document_library** du workspace (client.beta.libraries) :
- chaque signal / idée / verdict / envoi est un document JSON texte dans une
  bibliothèque dédiée « veille-startup-memoire » ;
- la dédup vectorielle des idées utilise les embeddings Mistral (mistral-embed)
  stockés dans le document + similarité cosinus calculée côté client (volume faible) ;
- l'état (dernier envoi de rapport, etc.) est un document spécial « STATE ».

Aucun secret : la clé API du workspace Studio suffit.
"""
from __future__ import annotations

import io
import json
import math
from datetime import datetime, timezone

from .config import get_settings

LIB_NAME = "veille-startup-memoire"
STATE_DOC = "STATE"


def _client():
    from mistralai.client import Mistral
    from .config import ensure_mistral_key
    ensure_mistral_key()
    return Mistral(api_key=get_settings().mistral_api_key or None)


def _lib_id() -> str:
    s = get_settings()
    if s.studio_library_id:
        return s.studio_library_id
    c = _client()
    for lib in c.beta.libraries.list():
        if lib.name == LIB_NAME:
            return lib.id
    return c.beta.libraries.create(name=LIB_NAME, description="Mémoire du système de veille (signaux, idées, verdicts, envois)").id


def _upload(lib_id: str, name: str, payload: dict) -> None:
    c = _client()
    data = json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8")
    from mistralai.client.models import File
    c.beta.libraries.documents.upload(library_id=lib_id, file=File(file_name=f"{name}.json", content=data))


def _list_docs(lib_id: str) -> list[dict]:
    c = _client()
    docs = []
    for d in c.beta.libraries.documents.list(library_id=lib_id):
        try:
            txt = c.beta.libraries.documents.text_content(library_id=lib_id, document_id=d.id)
            docs.append(json.loads(txt))
        except Exception:
            continue
    return docs


def _embed(text: str) -> list[float]:
    c = _client()
    return c.embeddings.create(model=get_settings().model_embed, inputs=[text]).data[0].embedding


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(x * x for x in b)) or 1.0
    return dot / (na * nb)


class StudioMemory:
    """Mémoire Studio : mêmes opérations que la couche SQL (signaux, idées, envois)."""

    def __init__(self):
        self.lib_id = _lib_id()

    # --- signaux ---
    def add_signal(self, signal) -> None:
        _upload(self.lib_id, f"sig_{signal.signal_id}", {"kind": "signal", **signal.model_dump(mode="json")})

    def signaux_non_traites(self) -> list[dict]:
        return [d for d in _list_docs(self.lib_id)
                if d.get("kind") == "signal" and not d.get("traite_par_cycle")]

    def marquer_traites(self, cycle_id: str, signal_ids: list[str]) -> None:
        docs = _list_docs(self.lib_id)
        for d in docs:
            if d.get("kind") == "signal" and d.get("signal_id") in signal_ids:
                d["traite_par_cycle"] = cycle_id
                _upload(self.lib_id, f"sig_{d['signal_id']}", d)

    # --- idées + dédup vectorielle ---
    def add_idee(self, idee) -> None:
        text = f"{idee.nom_provisoire} {idee.pitch} {' '.join(idee.secteurs)}"
        _upload(self.lib_id, f"ide_{idee.idee_id}", {
            "kind": "idee", "idee_id": idee.idee_id, "nom": idee.nom_provisoire,
            "pitch": idee.pitch, "secteurs": idee.secteurs, "signal_ids": idee.signal_ids,
            "statut": idee.statut, "score": idee.score,
            "embedding": _embed(text)})

    def idees_similaires(self, texte: str, seuil: float = 0.85, top: int = 5) -> list[tuple[str, float, dict]]:
        vec = _embed(texte)
        out = []
        for d in _list_docs(self.lib_id):
            if d.get("kind") == "idee" and d.get("embedding"):
                sim = _cosine(vec, d["embedding"])
                if sim >= seuil:
                    out.append((d["idee_id"], sim, d))
        out.sort(key=lambda x: x[1], reverse=True)
        return out[:top]

    def enrichir_idee(self, idee_id: str, nouveaux_signal_ids: list[str]) -> None:
        for d in _list_docs(self.lib_id):
            if d.get("kind") == "idee" and d.get("idee_id") == idee_id:
                d["signal_ids"] = sorted(set(d.get("signal_ids", [])) | set(nouveaux_signal_ids))
                _upload(self.lib_id, f"ide_{idee_id}", d)
                return

    def set_statut_idee(self, idee_id: str, statut: str, score: float | None) -> None:
        for d in _list_docs(self.lib_id):
            if d.get("kind") == "idee" and d.get("idee_id") == idee_id:
                d["statut"] = statut
                d["score"] = score
                _upload(self.lib_id, f"ide_{idee_id}", d)
                return

    def idees_statut(self, statut: str) -> list[dict]:
        return [d for d in _list_docs(self.lib_id) if d.get("kind") == "idee" and d.get("statut") == statut]

    # --- verdicts / dossiers / coûts (historique) ---
    def add_verdict(self, verdict) -> None:
        _upload(self.lib_id, f"ver_{verdict.idee_id}_{int(datetime.now(timezone.utc).timestamp())}",
                {"kind": "verdict", **verdict.model_dump(mode="json")})

    def add_cout(self, cout) -> None:
        _upload(self.lib_id, f"cout_{cout.cycle_id}", {"kind": "cout", **cout.model_dump(mode="json")})

    # --- envois de rapport (cadence 3 jours) ---
    def dernier_envoi_reussi(self) -> datetime | None:
        for d in _list_docs(self.lib_id):
            if d.get("kind") == "state" and d.get("key") == "dernier_envoi":
                return datetime.fromisoformat(d["value"])
        return None

    def add_envoi(self, statut: str, objet: str) -> None:
        for d in _list_docs(self.lib_id):
            if d.get("kind") == "state" and d.get("key") == "dernier_envoi":
                pass
        _upload(self.lib_id, STATE_DOC, {
            "kind": "state", "key": "dernier_envoi",
            "value": datetime.now(timezone.utc).isoformat() if statut == "envoye" else None,
            "dernier_statut": statut, "objet": objet})
