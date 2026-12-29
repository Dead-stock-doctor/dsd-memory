from fastapi.testclient import TestClient

from app.main import app
from app.settings import settings

client = TestClient(app)


def test_health():
    assert client.get("/health").json() == {"service": "memory", "status": "ok"}


def test_settings_load():
    assert settings.env == "dev" and settings.log_level


def test_reset_forbidden_outside_dev(monkeypatch):
    monkeypatch.setattr(settings, "env", "prod")
    assert client.post("/admin/reset").status_code == 403


def test_contract_rejects_bad_bodies():
    assert client.patch("/lessons/x", json={"status": "candidate"}).status_code == 422
    assert client.post("/lessons", json={"situation": "s", "advice": "a", "suggested_discount_pct": 30}).status_code == 422


def test_metrics_endpoint():
    """D61: every service serves Prometheus metrics at /metrics."""
    from fastapi.testclient import TestClient as _Client

    r = _Client(app).get("/metrics")
    assert r.status_code == 200 and "dsd_llm_calls_total" in r.text
