from fastapi.testclient import TestClient

from app.main import app
from app.settings import settings

client = TestClient(app)


def test_health():
    assert client.get("/health").json() == {"service": "memory", "status": "ok"}


def test_endpoints_are_todo():
    r = client.get("/posteriors?keys=a&keys=b")
    assert r.status_code == 501 and r.json() == {"todo": "C"}


def test_settings_load():
    assert settings.env == "dev" and settings.log_level
