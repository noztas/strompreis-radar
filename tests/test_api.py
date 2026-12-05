from fastapi.testclient import TestClient

from api.main import app

client = TestClient(app)


def test_health():
    response = client.get("/health")                 # 1: which endpoint?
    assert response.status_code == 200               # 2: which code = success?
    assert response.json() == {"status": "ok"}


def test_too_many_hours():
    response = client.get("/cheapest-hours?date=2026-12-06&hours=30")   # 3: a wrong number
    assert response.status_code == 422               # 4: which code = wrong input?