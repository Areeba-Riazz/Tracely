from pathlib import Path

from fastapi.testclient import TestClient

from app import cache, config
from app.main import app, limiter
from app.ratelimit import RateLimiter, get_client_ip
from app.schemas import Diagnosis


client = TestClient(app)


def _sample_diagnosis() -> Diagnosis:
    return Diagnosis(
        scenario_id="laptop",
        mode="cached",
        summary="Tool results included an over-budget laptop.",
        attempts=[],
        root_cause=None,
        also_sufficient=[],
        regression_test="",
        suggested_fix="",
        limitations=["test fixture"],
        events=["cached"],
    )


def test_health_and_config():
    h = client.get("/api/health")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"
    assert h.json()["llm"] in ("live", "fallback")
    c = client.get("/api/config")
    assert c.status_code == 200
    assert "product_name" in c.json()
    assert "model" in c.json()


def test_scenarios_omit_true_root_step():
    listing = client.get("/api/scenarios")
    assert listing.status_code == 200
    ids = {row["id"] for row in listing.json()}
    assert {"laptop", "refund", "meeting"} <= ids
    for row in listing.json():
        assert "true_root_step" not in row
    detail = client.get("/api/scenarios/laptop")
    assert detail.status_code == 200
    body = detail.json()
    assert "true_root_step" not in body
    assert "true_failure_type" not in body
    assert body["id"] == "laptop"


def test_fleet_unresolved_counts_add_up():
    r = client.get("/api/fleet")
    assert r.status_code == 200
    data = r.json()
    causes = {g["cause"] for g in data["groups"]}
    assert "unresolved" in causes
    assert data["verified"] + data["unresolved"] == data["total"]
    grouped = sum(g["count"] for g in data["groups"])
    assert grouped == data["total"]


def test_eval_endpoint_shape():
    r = client.get("/api/eval")
    assert r.status_code == 200
    data = r.json()
    assert data.get("status") in ("ok", "missing")


def test_live_without_key_returns_cached(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LLM_API_KEY", "")
    monkeypatch.setattr(config, "CACHE_DIR", tmp_path)
    cache.save_cached(_sample_diagnosis(), tmp_path)
    r = client.post("/api/diagnose/laptop?mode=live")
    assert r.status_code == 200
    body = r.json()
    assert body["mode"] == "cached"
    assert "true_root_step" not in body


def test_oversized_body_413():
    huge = "x" * (60 * 1024)
    r = client.post(
        "/api/diagnose/custom",
        json={
            "task": huge,
            "steps": [{"id": 1, "type": "plan", "content": "go"}],
        },
        headers={"content-length": str(len(huge) + 200)},
    )
    assert r.status_code == 413


def test_rate_limit_falls_back_to_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LLM_API_KEY", "test-key")
    monkeypatch.setattr(config, "CACHE_DIR", tmp_path)
    cache.save_cached(_sample_diagnosis(), tmp_path)
    app.dependency_overrides = {}
    tight = RateLimiter(max_per_hour=0)
    monkeypatch.setattr("app.main.limiter", tight)
    # TestClient uses the limiter object imported in the module
    import app.main as mainmod

    monkeypatch.setattr(mainmod, "limiter", tight)
    r = client.post("/api/diagnose/laptop?mode=live")
    assert r.status_code == 200
    body = r.json()
    assert body["mode"] == "cached"
    assert any("rate limit" in line.lower() for line in body["limitations"])


def test_get_client_ip_and_forwarded_for():
    from unittest.mock import MagicMock

    req_with_forwarded = MagicMock()
    req_with_forwarded.headers = {"x-forwarded-for": "203.0.113.195, 70.41.3.18, 150.172.238.178"}
    req_with_forwarded.client = MagicMock(host="10.0.0.1")
    assert get_client_ip(req_with_forwarded) == "203.0.113.195"

    req_without_forwarded = MagicMock()
    req_without_forwarded.headers = {}
    req_without_forwarded.client = MagicMock(host="192.168.1.50")
    assert get_client_ip(req_without_forwarded) == "192.168.1.50"

    req_no_client = MagicMock()
    req_no_client.headers = {}
    req_no_client.client = None
    assert get_client_ip(req_no_client) == "127.0.0.1"
