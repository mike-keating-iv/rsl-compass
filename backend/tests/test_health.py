from fastapi.testclient import TestClient

from rsl_compass.api.main import app


def test_health() -> None:
    assert TestClient(app).get("/health").json() == {"status": "ok"}
