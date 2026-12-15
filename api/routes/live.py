"""Paced live-execution endpoints (SSE streaming + controls).

The engine itself advances event-by-event while clients watch: a
background thread steps the existing SimPy environment and sleeps
between steps. Snapshots are serialized from the live engine objects;
nothing is simulated in the API layer or fabricated. The instant
``POST /simulations/run`` behavior is unchanged.
"""

from __future__ import annotations

import asyncio
import json
import logging

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, StreamingResponse

from api.schemas import LiveSpeedRequest, LiveStartRequest
from api.services import live_service
from api.services.live_service import live_manager
from api.services.simulation_service import build_config

logger = logging.getLogger(__name__)
router = APIRouter(tags=["live-simulations"])


def _error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message}})


def _session_or_404(session_id: str):
    run = live_manager.get(session_id)
    if run is None:
        return None, _error(404, "session_not_found", "Live simulation session not found.")
    return run, None


@router.post("/simulations/live", status_code=201)
def start_live(request_body: LiveStartRequest):
    try:
        cfg = build_config(request_body.config)
    except ValueError as exc:
        return _error(422, "invalid_scenario", str(exc))
    try:
        run = live_manager.create(cfg, request_body.speed)
    except ValueError as exc:
        return _error(422, "invalid_scenario", str(exc))
    return {
        "session_id": run.session_id,
        "status": run.status,
        "speed": run.speed,
        "horizon_minutes": cfg.horizon_minutes,
    }


@router.get("/simulations/live/{session_id}")
def get_live(session_id: str):
    run, err = _session_or_404(session_id)
    if err is not None:
        return err
    return run.snapshot()


@router.post("/simulations/live/{session_id}/pause")
def pause_live(session_id: str):
    run, err = _session_or_404(session_id)
    if err is not None:
        return err
    run.pause()
    snap = run.snapshot()
    return {"session_id": session_id, "status": snap["status"], "sim_time": snap["sim_time"], "speed": snap["speed"]}


@router.post("/simulations/live/{session_id}/resume")
def resume_live(session_id: str):
    run, err = _session_or_404(session_id)
    if err is not None:
        return err
    run.resume()
    snap = run.snapshot()
    return {"session_id": session_id, "status": snap["status"], "sim_time": snap["sim_time"], "speed": snap["speed"]}


@router.post("/simulations/live/{session_id}/speed")
def speed_live(session_id: str, request_body: LiveSpeedRequest):
    run, err = _session_or_404(session_id)
    if err is not None:
        return err
    run.set_speed(request_body.speed)
    snap = run.snapshot()
    return {"session_id": session_id, "status": snap["status"], "sim_time": snap["sim_time"], "speed": snap["speed"]}


@router.delete("/simulations/live/{session_id}")
def delete_live(session_id: str):
    run = live_manager.delete(session_id)
    if run is None:
        return _error(404, "session_not_found", "Live simulation session not found.")
    return {"session_id": session_id, "status": "cancelled"}


async def _stream(session_id: str, run, from_event: int):
    cursor = from_event
    last_key = None
    try:
        while True:
            snap = await asyncio.to_thread(run.snapshot, cursor)
            cursor = snap["next_from"]
            key = (snap["status"], snap["next_from"], round(snap["sim_time"], 6))
            if key != last_key or snap["new_events"]:
                last_key = key
                if snap["status"] == live_service.COMPLETED:
                    yield "event: completed\n"
                    yield "data: " + json.dumps({"session_id": session_id, "result": snap["run"]}) + "\n\n"
                    return
                if snap["status"] == live_service.FAILED:
                    yield "event: failed\n"
                    yield "data: " + json.dumps({"session_id": session_id, "error": snap["error"] or "Live simulation execution failed."}) + "\n\n"
                    return
                if snap["status"] == live_service.CANCELLED:
                    yield "event: cancelled\n"
                    yield "data: " + json.dumps({"session_id": session_id}) + "\n\n"
                    return
                yield "event: snapshot\n"
                yield "data: " + json.dumps(snap) + "\n\n"
            await asyncio.sleep(0.2)
    except asyncio.CancelledError:
        # Client disconnected (e.g. page unload): the session thread keeps
        # running server-side; a later stream reconnects with ?from=.
        raise


@router.get("/simulations/live/{session_id}/stream")
async def stream_live(session_id: str, request: Request, from_event: int = 0):
    run, err = _session_or_404(session_id)
    if err is not None:
        return err
    return StreamingResponse(
        _stream(session_id, run, max(from_event, 0)),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
