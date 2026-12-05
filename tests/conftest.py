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


@pytest.fixture
def german(monkeypatch):
    """Run the test under the German pack (LANGUAGE=de)."""
    monkeypatch.setenv("LANGUAGE", "de")
    get_settings.cache_clear()
    yield PACKS["de"]
    monkeypatch.delenv("LANGUAGE")
    get_settings.cache_clear()
