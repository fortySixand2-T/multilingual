from __future__ import annotations

import pytest

from app.config.settings import get_settings
from app.lang import PACKS


@pytest.fixture
def spanish(monkeypatch):
    """Run the test under the Spanish pack (LANGUAGE=es)."""
    monkeypatch.setenv("LANGUAGE", "es")
    get_settings.cache_clear()
    yield PACKS["es"]
    monkeypatch.delenv("LANGUAGE")
    get_settings.cache_clear()
