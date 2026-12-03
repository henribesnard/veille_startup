import os
import sys
from pathlib import Path

os.environ.setdefault("VEILLE_LLM_MODE", "stub")
os.environ.setdefault("DATABASE_URL", "sqlite:///./test_veille.db")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest


@pytest.fixture()
def engine(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/test.db")
    from veille.config import get_settings
    get_settings.cache_clear()
    from veille import db
    eng = db.get_engine()
    yield eng
    eng.dispose()
    get_settings.cache_clear()
