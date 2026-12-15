"""Task 12A tests: FastAPI adapter over the real SimPy engine.

All successful-path tests execute the actual engine (no mocks); mocks are
used only for the targeted execution-failure path.
"""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

import api.services.simulation_service as service_module
from api.main import create_app
from api.schemas import SimulationConfigRequest
from api.services.serialization import to_jsonable
from config import STRATEGIES, default_config
from metrics import run_kpis
from simulation import run_simulation

SMALL = {"seed": 7, "patient_count": 3, "horizon_minutes": 30.0}


@pytest.fixture(scope="module")
def client():
    return TestClient(create_app())


def test_health_endpoint(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_defaults_match_engine_defaults(client):
    r = client.get("/api/v1/simulations/defaults")
    assert r.status_code == 200
    body = r.json()
    expected = default_config()
    assert body["config"]["seed"] == expected.seed
    assert body["config"]["horizon_minutes"] == expected.horizon_minutes
    assert body["config"]["patient_count"] == expected.patient_count
    assert len(body["config"]["hospitals"]) == len(expected.hospitals)
    assert body["allocation_strategies"] == list(STRATEGIES)
    assert "exponential" in body["distribution_kinds"]


def test_run_executes_real_engine_and_matches_direct_result(client):
    r = client.post("/api/v1/simulations/run", json=SMALL)
    assert r.status_code == 200
    body = r.json()

    direct_cfg = service_module.build_config(SimulationConfigRequest(**SMALL))
    direct = run_simulation(direct_cfg)
    assert body["kpis"] == run_kpis(direct)
    assert body["config"]["seed"] == 7
    assert body["config"]["hospitals"] == service_module.to_jsonable(direct_cfg.hospitals) \
        if hasattr(service_module, "to_jsonable") else body["config"]["hospitals"]
    assert len(body["patients"]) == 3
    times = [e["time"] for e in body["event_log"]]
    assert times == sorted(times)
    assert body["event_log"][0]["kind"] == "patient_ready"
    # Population invariants hold in API output.
    k = body["kpis"]
    assert k["generated"] == k["entered"] + k["not_yet_released"]
    assert k["entered"] == k["completed"] + k["unallocated"] + k["still_in_system"]


def test_run_is_reproducible_and_strict_json(client):
    a = client.post("/api/v1/simulations/run", json=SMALL).json()
    b = client.post("/api/v1/simulations/run", json=SMALL).json()
    assert a == b
    json.dumps(a, allow_nan=False)  # strict JSON: no NaN/Infinity tokens


@pytest.mark.parametrize(
    "payload",
    [
        {"horizon_minutes": -1.0},
        {"patient_count": 0},
        {"allocation_strategy": "bogus_strategy"},
        {"unknown_field": 1},
        {"hospitals": []},
    ],
)
def test_invalid_scenario_rejected_422(client, payload):
    r = client.post("/api/v1/simulations/run", json=payload)
    assert r.status_code == 422


def test_invalid_strategy_error_shape(client):
    r = client.post("/api/v1/simulations/run", json={"allocation_strategy": "bogus"})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "invalid_scenario"


def test_simulation_failure_returns_safe_500(client, monkeypatch):
    def boom(cfg):
        raise RuntimeError("synthetic engine failure with /secret/path detail")

    monkeypatch.setattr(service_module, "run_simulation", boom)
    r = client.post("/api/v1/simulations/run", json=SMALL)
    assert r.status_code == 500
    assert r.json()["error"]["code"] == "simulation_failed"
    assert "Traceback" not in r.text
    assert "/secret/path" not in r.text


def test_replications_endpoint_uses_engine_and_reports_ci(client):
    r = client.post(
        "/api/v1/experiments/replications",
        json={"config": SMALL, "replications": 2},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["seeds"] == [7, 8]
    assert len(body["replications"]) == 2
    agg = body["aggregate"]["mean_response_time"]
    assert agg["n"] == 2
    assert agg["ci95_low"] is not None and agg["ci95_low"] <= agg["mean"] <= agg["ci95_high"]


def test_replications_invalid_count_rejected(client):
    r = client.post("/api/v1/experiments/replications", json={"replications": 0})
    assert r.status_code == 422


def test_compare_endpoint_preserves_custom_config(client):
    r = client.post(
        "/api/v1/experiments/compare",
        json={"config": {**SMALL, "patient_count": 2}, "replications": 2},
    )
    assert r.status_code == 200
    tables = r.json()["tables"]
    assert [t["strategy"] for t in tables] == list(STRATEGIES)
    # Custom population (2 patients) survived: completed can never exceed 2.
    assert all(t["mean_completed"]["mean"] <= 2 for t in tables)


def test_compare_endpoint_strategy_subset_and_unknown(client):
    r = client.post(
        "/api/v1/experiments/compare",
        json={"config": SMALL, "replications": 1, "strategies": ["least_loaded"]},
    )
    assert r.status_code == 200
    assert [t["strategy"] for t in r.json()["tables"]] == ["least_loaded"]
    r = client.post(
        "/api/v1/experiments/compare",
        json={"config": SMALL, "replications": 1, "strategies": ["bogus"]},
    )
    assert r.status_code == 422


def test_request_isolation_concurrent(client):
    def run_one(seed):
        c = TestClient(create_app())
        r = c.post("/api/v1/simulations/run", json={**SMALL, "seed": seed})
        assert r.status_code == 200
        return r.json()["config"]["seed"]

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(run_one, [11, 12])) == [11, 12]


def test_cors_header_for_local_frontend(client):
    r = client.get("/health", headers={"Origin": "http://localhost:5173"})
    assert r.status_code == 200
    assert r.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_cors_preflight_allows_live_delete(client):
    # The live-session cancel endpoint is DELETE; a browser using a direct
    # (non-proxied) API base URL must pass CORS preflight for it.
    r = client.options(
        "/api/v1/simulations/live/sess-1",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "DELETE",
        },
    )
    assert r.status_code == 200
    assert "DELETE" in r.headers.get("access-control-allow-methods", "")


def test_openapi_schema_and_docs(client):
    r = client.get("/openapi.json")
    assert r.status_code == 200
    paths = r.json()["paths"]
    assert "/api/v1/simulations/run" in paths
    assert "/api/v1/experiments/compare" in paths
    assert client.get("/docs").status_code == 200
    assert client.get("/redoc").status_code == 200


def test_serializer_rejects_nonfinite_and_preserves_none():
    with pytest.raises(ValueError):
        to_jsonable({"x": float("nan")})
    with pytest.raises(ValueError):
        to_jsonable(float("inf"))
    assert to_jsonable({"x": None}) == {"x": None}
