import pytest
from fastapi.testclient import TestClient
from app.main import app

@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c

def test_health_endpoint(client):
    res = client.get("/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "healthy"
    assert "mode" in data

def test_pages_rendered(client):
    assert client.get("/").status_code == 200
    assert client.get("/incharge").status_code == 200
    assert client.get("/dashboard").status_code == 200

def test_wards_geojson_served(client):
    res = client.get("/api/geo/wards-geojson")
    assert res.status_code == 200
    data = res.json()
    assert data["type"] == "FeatureCollection"
    assert len(data["features"]) == 100

def test_dashboard_stats_served(client):
    res = client.get("/api/dashboard/stats")
    assert res.status_code == 200
    data = res.json()
    assert "city_stats" in data
    assert "ward_stats" in data
    assert data["city_stats"]["total_tickets"] >= 30

def test_fast_forward_sweep(client):
    res = client.post("/api/admin/fast-forward", json={"hours": 6})
    assert res.status_code == 200
    data = res.json()
    assert data["hours_advanced"] == 6
