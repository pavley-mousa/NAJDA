"""Paced live execution: same engine, stepped and streamed.

Verifies determinism (identical final payloads at any speed vs the
instant path), chronological event order, real wall-clock pacing,
pause/resume freezing the environment, cancellation leaving no running
thread, and the SSE/control HTTP surface.
"""

from __future__ import annotations

import json
import threading
import time

import pytest
from fastapi.testclient import TestClient

from api.main import create_app
from api.schemas import SimulationConfigRequest
from api.services.live_service import LiveRun, live_manager
from api.services.simulation_service import build_config, run_simulation_request

FAST = 1_000_000.0  # sim-minutes per real second: pacing sleeps ~0


def _wait_status(run: LiveRun, status: str, timeout: float = 20.0) -> dict:
    deadline = time.monotonic() + timeout
    snap = run.snapshot()
    while snap["status"] != status and time.monotonic() < deadline:
        time.sleep(0.02)
        snap = run.snapshot()
    assert snap["status"] == status, f"expected {status}, got {snap['status']}: {snap.get('error')}"
    return snap


def _instant(config: dict) -> dict:
    return run_simulation_request(SimulationConfigRequest(**config))


def test_live_final_result_matches_instant_at_huge_speed():
    config = {"seed": 7, "patient_count": 12, "horizon_minutes": 60}
    run = live_manager.create(build_config(SimulationConfigRequest(**config)), FAST)
    try:
        snap = _wait_status(run, "completed")
        assert snap["run"] == _instant(config)
    finally:
        live_manager.delete(run.session_id)


def test_live_events_are_chronological_and_complete():
    config = {"seed": 42, "patient_count": 20, "horizon_minutes": 90}
    run = live_manager.create(build_config(SimulationConfigRequest(**config)), FAST)
    try:
        snap = _wait_status(run, "completed")
        times = [e["time"] for e in snap["run"]["event_log"]]
        assert times == sorted(times)
        assert snap["run"]["event_log"] == _instant(config)["event_log"]
        assert snap["progress_pct"] == 100.0
        assert snap["sim_time"] == 90
    finally:
        live_manager.delete(run.session_id)


def test_pacing_takes_real_time():
    # Events span the 10-minute horizon (default seed-42 population), so at
    # 5 sim-min/sec the run must take ~2 real seconds (not instant).
    config = {"seed": 42, "patient_count": 36, "horizon_minutes": 10}
    start = time.monotonic()
    run = live_manager.create(build_config(SimulationConfigRequest(**config)), 5.0)
    try:
        _wait_status(run, "completed", timeout=15.0)
        elapsed = time.monotonic() - start
        assert elapsed >= 1.2, f"paced run finished suspiciously fast: {elapsed:.2f}s"
        assert elapsed < 8.0
    finally:
        live_manager.delete(run.session_id)


def test_higher_speed_finishes_proportionally_sooner():
    # Speed changes pacing only: 8 sim-min/sec must beat 2 sim-min/sec by a
    # wide margin on the same horizon (identical final payloads are proven
    # by the determinism tests above).
    config = {"seed": 42, "patient_count": 36, "horizon_minutes": 10}
    durations = {}
    for label, speed in (("2x", 2.0), ("8x", 8.0)):
        start = time.monotonic()
        run = live_manager.create(build_config(SimulationConfigRequest(**config)), speed)
        try:
            _wait_status(run, "completed", timeout=20.0)
            durations[label] = time.monotonic() - start
        finally:
            live_manager.delete(run.session_id)
    assert durations["2x"] > durations["8x"] * 2
    assert durations["2x"] >= 3.0  # ~5s expected, with overhead tolerance


def test_pause_freezes_and_resume_completes_identically():
    config = {"seed": 11, "patient_count": 6, "horizon_minutes": 30}
    run = live_manager.create(build_config(SimulationConfigRequest(**config)), 2.0)
    try:
        # Wait until the simulation has actually advanced, then pause.
        deadline = time.monotonic() + 10
        while run.snapshot()["sim_time"] <= 0 and time.monotonic() < deadline:
            time.sleep(0.02)
        run.pause()
        time.sleep(0.3)  # let any in-flight step/pacing slice settle
        frozen_a = run.snapshot()
        assert frozen_a["status"] == "paused"
        time.sleep(0.5)
        frozen_b = run.snapshot()
        assert frozen_b["sim_time"] == frozen_a["sim_time"]
        assert frozen_b["run"]["event_log"] == frozen_a["run"]["event_log"]

        run.resume()
        run.set_speed(FAST)
        snap = _wait_status(run, "completed")
        assert snap["run"] == _instant(config)
    finally:
        live_manager.delete(run.session_id)


def test_cancel_stops_thread_without_orphan():
    config = {"seed": 9, "patient_count": 10, "horizon_minutes": 120}
    run = LiveRun(build_config(SimulationConfigRequest(**config)), 1.0).start()
    try:
        deadline = time.monotonic() + 10
        while run.snapshot()["sim_time"] <= 0 and time.monotonic() < deadline:
            time.sleep(0.02)
        run.cancel()
        run.thread.join(timeout=5.0)
        assert not run.thread.is_alive()
        assert run.status == "cancelled"
        assert run.result_payload is None
    finally:
        run.cancel()
        run.thread.join(timeout=5.0)


def test_manager_delete_cancels_and_removes():
    run = live_manager.create(
        build_config(SimulationConfigRequest(seed=2, patient_count=5, horizon_minutes=120)), 1.0
    )
    removed = live_manager.delete(run.session_id)
    assert removed is run
    assert not run.thread.is_alive()
    assert live_manager.get(run.session_id) is None


@pytest.fixture()
def client():
    return TestClient(create_app())


def test_live_http_controls_and_validation(client):
    bad = client.post("/api/v1/simulations/live", json={"config": {"seed": 1}, "speed": 0})
    assert bad.status_code == 422
    assert bad.json()["error"]["code"] in {"validation_error", "invalid_scenario"} or "detail" in bad.json()

    missing = client.post("/api/v1/simulations/live/nope/pause")
    assert missing.status_code == 404

    started = client.post(
        "/api/v1/simulations/live",
        json={"config": {"seed": 4, "patient_count": 5, "horizon_minutes": 120}, "speed": 1.0},
    )
    assert started.status_code == 201, started.text
    sid = started.json()["session_id"]
    try:
        paused = client.post(f"/api/v1/simulations/live/{sid}/pause")
        assert paused.status_code == 200 and paused.json()["status"] == "paused"
        sped = client.post(f"/api/v1/simulations/live/{sid}/speed", json={"speed": FAST})
        assert sped.status_code == 200 and sped.json()["speed"] == FAST
        resumed = client.post(f"/api/v1/simulations/live/{sid}/resume")
        assert resumed.status_code == 200 and resumed.json()["status"] == "running"
    finally:
        deleted = client.delete(f"/api/v1/simulations/live/{sid}")
        assert deleted.status_code == 200
    assert client.get(f"/api/v1/simulations/live/{sid}").status_code == 404


def test_live_sse_stream_delivers_completed_final_payload(client):
    config = {"seed": 13, "patient_count": 6, "horizon_minutes": 30}
    started = client.post(
        "/api/v1/simulations/live", json={"config": config, "speed": FAST}
    )
    assert started.status_code == 201, started.text
    sid = started.json()["session_id"]
    completed_payload = None
    saw_snapshot = False
    try:
        with client.stream("GET", f"/api/v1/simulations/live/{sid}/stream") as resp:
            assert resp.status_code == 200
            event_name = None
            for line in resp.iter_lines():
                if line.startswith("event:"):
                    event_name = line.split(":", 1)[1].strip()
                elif line.startswith("data:") and event_name:
                    if event_name == "snapshot":
                        saw_snapshot = True
                    elif event_name == "completed":
                        completed_payload = json.loads(line.split(":", 1)[1].strip())
                        break
        assert completed_payload is not None
        assert completed_payload["result"] == _instant(config)
    finally:
        client.delete(f"/api/v1/simulations/live/{sid}")
