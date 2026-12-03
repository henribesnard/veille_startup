"""R\u00e9gressions d\u00e9ploiement Studio :
- le token SA rotatif doit invalider le cache de get_settings (sinon 401 apr\u00e8s rotation) ;
- le contenu d'un message chat peut \u00eatre une liste de chunks (ThinkChunk/TextChunk)."""
import json
from pathlib import Path
from types import SimpleNamespace

from veille.config import ensure_mistral_key, get_settings
from veille.llm import LLMClient, _content_to_str
from veille import schemas


def test_ensure_mistral_key_invalide_le_cache_settings(monkeypatch, tmp_path):
    monkeypatch.setenv("MISTRAL_API_KEY", "token-initial")
    get_settings.cache_clear()
    assert get_settings().mistral_api_key == "token-initial"

    def fake_read_text(self, *a, **kw):
        if str(self) == "/var/run/cr/tokens/mistral":
            return "token-rotatif\n"
        raise OSError("fichier absent")

    monkeypatch.setattr(Path, "read_text", fake_read_text)
    ensure_mistral_key()
    # le cache a \u00e9t\u00e9 invalid\u00e9 : get_settings() relit le nouveau token
    assert get_settings().mistral_api_key == "token-rotatif"
    get_settings.cache_clear()


def test_content_to_str_chunks(monkeypatch):
    chunks = [
        SimpleNamespace(thinking=[SimpleNamespace(text="raisonnement interne {x}")]),
        SimpleNamespace(text='{"a": 1}'),
        SimpleNamespace(text='{"b": 2}'),
        SimpleNamespace(text=None),
    ]
    assert _content_to_str(chunks) == '{"a": 1}{"b": 2}'
    assert _content_to_str("texte simple") == "texte simple"
    assert _content_to_str(None) == ""


def _fake_client_chunks(monkeypatch):
    from mistralai.client import Mistral

    signal_json = json.dumps({"signal_id": "s-chunk", "source": "x",
                              "date_publication": "2026-01-01T00:00:00+00:00",
                              "type": "tendance", "resume": "r", "secteurs": [],
                              "pertinence_france": 3, "force_signal": 3})

    def fake_complete(**kw):
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=[
                SimpleNamespace(thinking=[SimpleNamespace(text="pensaient")]),
                SimpleNamespace(text=signal_json),
            ]))],
            usage=SimpleNamespace(prompt_tokens=7, completion_tokens=3))

    def fake_init(self, **kw):
        self.chat = SimpleNamespace(complete=fake_complete)

    monkeypatch.setattr(Mistral, "__init__", fake_init)


def test_chat_structured_avec_chunks(monkeypatch):
    monkeypatch.setenv("VEILLE_LLM_MODE", "chat")
    get_settings.cache_clear()
    _fake_client_chunks(monkeypatch)
    out = LLMClient().complete_structured("sys", "user", schemas.Signal)
    assert out.signal_id == "s-chunk"
    get_settings.cache_clear()


def test_extrait_cle_tronque_au_lieu_de_rejeter():
    from veille.schemas import Signal
    from datetime import datetime, timezone
    long_extrait = " ".join(["mot"] * 30)
    s = Signal(signal_id="x", source="src", url="https://x", date_publication=datetime.now(timezone.utc),
               type="tendance", resume="r", extrait_cle=long_extrait,
               secteurs=[], pertinence_france=3, force_signal=3)
    assert len(s.extrait_cle.split()) <= 15
    assert s.extrait_cle.endswith("\u2026")


def test_chat_retry_sur_erreur_transitoire(monkeypatch):
    """Un 520 Cloudflare transitoire doit \u00eatre retent\u00e9, pas propag\u00e9 imm\u00e9diatement."""
    import json
    from types import SimpleNamespace
    from veille.llm import LLMClient, _chat_complete_avec_retry
    from veille.config import get_settings

    class FlakyChat:
        def __init__(self):
            self.n = 0
        def complete(self, **kw):
            self.n += 1
            if self.n < 3:
                raise RuntimeError("API error occurred: Status 520. Body: cloudflare error")
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps({
                    "signal_id": "s-retry", "source": "x",
                    "date_publication": "2026-01-01T00:00:00+00:00",
                    "type": "tendance", "resume": "r", "secteurs": [],
                    "pertinence_france": 3, "force_signal": 3})))],
                usage=SimpleNamespace(prompt_tokens=1, completion_tokens=1))

    monkeypatch.setattr("time.sleep", lambda s: None)
    flaky = FlakyChat()
    res = _chat_complete_avec_retry(SimpleNamespace(chat=flaky), "m", [{"role": "user", "content": "x"}])
    assert flaky.n == 3
    assert "s-retry" in res.choices[0].message.content

    # erreur non transitoire : propag\u00e9e sans retry
    class FatalChat:
        def __init__(self):
            self.n = 0
        def complete(self, **kw):
            self.n += 1
            raise RuntimeError("Status 401. Body: Invalid API Key")
    fatal = FatalChat()
    try:
        _chat_complete_avec_retry(SimpleNamespace(chat=fatal), "m", [])
        assert False, "401 aurait d\u00fb \u00eatre propag\u00e9"
    except RuntimeError:
        pass
    assert fatal.n == 1
    get_settings.cache_clear()


def test_chat_retry_sur_read_timeout(monkeypatch):
    """Un ReadTimeout (génération longue) est transitoire : retenté."""
    from types import SimpleNamespace
    from veille.llm import _chat_complete_avec_retry

    class TimeoutThenOk:
        def __init__(self):
            self.n = 0
        def complete(self, **kw):
            self.n += 1
            if self.n == 1:
                raise TimeoutError("The read operation timed out")
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="ok"))],
                                   usage=None)

    monkeypatch.setattr("time.sleep", lambda s: None)
    t = TimeoutThenOk()
    res = _chat_complete_avec_retry(SimpleNamespace(chat=t), "m", [])
    assert t.n == 2
    assert res.choices[0].message.content == "ok"


def test_chat_structured_retry_sur_json_tronque(monkeypatch):
    """Une r\u00e9ponse JSON tronqu\u00e9e (EOF while parsing) doit \u00eatre retent\u00e9e."""
    import json
    from types import SimpleNamespace
    from veille.llm import LLMClient
    from veille.config import get_settings
    from veille import schemas

    bon = schemas.Evaluation(idee_id="i1", analyste="a").model_dump_json()

    class TruncatedThenOk:
        def __init__(self):
            self.n = 0
        def complete(self, **kw):
            self.n += 1
            content = '{"idee_id": "i1", "ana' if self.n == 1 else bon
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
                usage=SimpleNamespace(prompt_tokens=1, completion_tokens=1))

    from mistralai.client import Mistral
    monkeypatch.setenv("VEILLE_LLM_MODE", "chat")
    get_settings.cache_clear()
    chat = TruncatedThenOk()
    monkeypatch.setattr(Mistral, "__init__", lambda self, **kw: setattr(self, "chat", SimpleNamespace(complete=chat.complete)))
    llm = LLMClient()
    out = llm.complete_structured("sys", "user", schemas.Evaluation)
    assert chat.n == 2
    assert out.idee_id == "i1"
    get_settings.cache_clear()
