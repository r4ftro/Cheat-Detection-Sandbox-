"""FastAPI app tests."""

from __future__ import annotations

from fastapi.testclient import TestClient

from sandbox.server.api import app


def test_health():
    client = TestClient(app)
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_scenarios_and_detectors():
    client = TestClient(app)
    scen = client.get("/api/scenarios").json()
    assert any(s["name"] == "all_in_one" for s in scen)
    det = client.get("/api/detectors").json()
    names = {d["name"] for d in det}
    assert {"kinematic", "statistical_aim", "behavioral", "integrity"}.issubset(names)


def test_run_endpoint_returns_report_with_timeline():
    client = TestClient(app)
    res = client.post("/api/run", json={"scenario": "speedhack", "seed": 1})
    assert res.status_code == 200
    data = res.json()
    assert data["scenario"] == "speedhack"
    assert any(p["overall_verdict"] != "clean" for p in data["players"])
    assert "timeline" in data
    assert "hero" in data["timeline"]


def test_run_unknown_scenario():
    client = TestClient(app)
    res = client.post("/api/run", json={"scenario": "nope", "seed": 0})
    assert res.status_code == 404


def test_index_served():
    client = TestClient(app)
    res = client.get("/")
    assert res.status_code == 200
    assert "Cheat Detection Sandbox" in res.text
