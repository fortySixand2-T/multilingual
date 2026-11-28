"""GET /health tells the SPA which language pack this deployment serves."""

import pytest
from fastapi.testclient import TestClient

from app.config.settings import get_settings
from app.main import create_app


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        ("fr", {"code": "fr", "name": "French", "locale": "fr-CA"}),
        ("es", {"code": "es", "name": "Spanish", "locale": "es-ES"}),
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
    assert res.json()["language"] == expected
