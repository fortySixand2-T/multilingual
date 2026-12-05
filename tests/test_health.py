"""GET /health tells the SPA which language pack this deployment serves."""

import pytest
from fastapi.testclient import TestClient

from app.config.settings import get_settings
from app.lang import get_pack
from app.main import create_app


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        ("fr", {"code": "fr", "name": "French", "locale": "fr-CA"}),
        ("es", {"code": "es", "name": "Spanish", "locale": "es-ES"}),
        ("de", {"code": "de", "name": "German", "locale": "de-DE"}),
    ],
)
def test_health_reports_the_active_language_pack(monkeypatch, code, expected):
    monkeypatch.setenv("LANGUAGE", code)
    get_settings.cache_clear()
    try:
        res = TestClient(create_app()).get("/health")
    finally:
        get_settings.cache_clear()
    assert res.status_code == 200
    lang = res.json()["language"]
    assert {k: lang[k] for k in expected} == expected
    # Every pack fills the same UI keys, so the SPA never falls back to French copy.
    assert set(lang["ui"]) == set(get_pack("fr").ui)
    # Typed answers may spell out only German's letters (ä as ae); none elsewhere.
    want = {"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"} if code == "de" else {}
    assert lang["typed_spellings"] == want
