from fastapi.testclient import TestClient

from app.main import app
from app.settings import settings
from dsd_contracts import Beta
from dsd_contracts import api as A

client = TestClient(app)


def test_health():
    assert client.get("/health").json() == {"service": "memory", "status": "ok"}


def test_settings_load():
    assert settings.env == "dev" and settings.log_level


def test_endpoints_return_valid_empty_responses():
    r = client.post("/lessons", json={"situation": "s", "advice": "a", "suggested_discount": 0.3})
    assert r.status_code == 201 and A.LessonView.model_validate(r.json()).status == "candidate"
    assert client.get("/lessons", params={"status": "active"}).json() == []
    assert client.get("/lessons/search", params={"situation": "s", "k": 5, "category": "dairy"}).json() == []
    assert client.patch("/lessons/x", json={"status": "pinned"}).status_code == 404
    assert client.post("/lessons/x/feedback", json={"success": True}).status_code == 404
    assert client.get("/posteriors", params=[("keys", "a"), ("keys", "b")]).json() == {}
    body = {"dairy:6-12:20": {"alpha": 2.0, "beta": 1.0}}
    assert {k: Beta(**v) for k, v in client.put("/posteriors", json=body).json().items()} == \
        {"dairy:6-12:20": Beta(alpha=2, beta=1)}
    assert A.Ack.model_validate(client.post("/admin/reset").json()).ok


def test_reset_forbidden_outside_dev(monkeypatch):
    monkeypatch.setattr(settings, "env", "prod")
    assert client.post("/admin/reset").status_code == 403


def test_contract_rejects_bad_bodies():
    assert client.patch("/lessons/x", json={"status": "candidate"}).status_code == 422
    assert client.post("/lessons", json={"situation": "s", "advice": "a", "suggested_discount_pct": 30}).status_code == 422
