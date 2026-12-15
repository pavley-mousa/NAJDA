# NAJDA Simulation API (Task 12A backend)

NAJDA is a discrete-event **simulation and analysis platform** for synthetic
emergency-response scenarios. This API executes the existing SimPy engine on
hypothetical configurations and returns completed simulated results. It does
not receive real emergency calls, dispatch real ambulances, track locations,
or connect to real hospitals. All entities, locations, and timestamps are
simulated; timestamps are **simulated time**, distinct from wall-clock API
execution time.

## Installation

```bash
pip install -r requirements.txt
```

## Run locally

```bash
uvicorn api.main:app --reload --port 8000
```

Then open `http://localhost:8000/docs` (Swagger UI), `/redoc`, or
`/openapi.json`.

## Endpoints

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Liveness only; never runs a simulation. |
| GET | `/api/v1/simulations/defaults` | Actual engine defaults (from `default_config()`), allocation strategies, priorities/services, distribution kinds, validation summary. |
| POST | `/api/v1/simulations/run` | Run one hypothetical scenario; returns effective config, KPIs (incl. censoring), patients, ambulance/hospital summaries, inventory snapshots, and the full event timeline. |
| POST | `/api/v1/experiments/replications` | Independent replications (`seeds = base.seed + i`); per-replication KPIs plus replication-level aggregates with Student-t CIs. |
| POST | `/api/v1/experiments/compare` | Strategy comparison via `compare_strategies(base_config=…)`; optional `strategies` subset. |

Request bodies mirror `SimulationConfig` fields (all optional; omitted
fields keep engine defaults). Unknown fields and invalid values return
HTTP 422 with a structured `{"error": {"code", "message"}}` body; engine
failures return a generic 500 (details logged server-side only).

### Example request

```http
POST /api/v1/simulations/run
Content-Type: application/json

{"seed": 7, "patient_count": 12, "horizon_minutes": 60}
```

The response contains the effective configuration actually used, the KPI
object identical in meaning to `metrics.run_kpis`, per-patient timestamps,
and the ordered simulated event log (times are simulated minutes).

## Live paced execution (SSE)

The same engine run can be watched progressively: the backend advances
the real SimPy environment event-by-event (`env.step()`) from a worker
thread and sleeps `delta_sim_minutes / speed` real seconds between
steps (1× = 1 simulated minute per real second). Playback speed changes
only wall-clock pacing — event order, calculations and the final result
are identical to the instant endpoint at every speed.

| Method | Path | Description |
|---|---|---|
| POST | `/api/v1/simulations/live` | Start a paced run. Body: `{config, speed}` (`speed` = simulated minutes per real second, > 0). Returns `201 {session_id, status, speed, horizon_minutes}`. |
| GET | `/api/v1/simulations/live/{session_id}/stream` | Server-Sent Events: `snapshot` frames (session status, `sim_time`, `progress_pct`, `speed`, `new_events`, and `run` — the instant-run payload shape for the state reached so far), then a terminal `completed` frame (`{session_id, result}` with the final validated payload), or `failed`/`cancelled`. Optional `?from_event=N` resumes deltas. |
| GET | `/api/v1/simulations/live/{session_id}` | Current snapshot (same shape as a `snapshot` frame). |
| POST | `/api/v1/simulations/live/{session_id}/pause` | Hold the engine at the current simulated time. |
| POST | `/api/v1/simulations/live/{session_id}/resume` | Continue stepping from the exact held activation. |
| POST | `/api/v1/simulations/live/{session_id}/speed` | Change pacing (`{speed}`); results are unchanged. |
| DELETE | `/api/v1/simulations/live/{session_id}` | Cancel the run: stops and joins the worker thread, removes the session. |

Unknown sessions return `404 {"error": {"code": "session_not_found", …}}`.
Disconnecting the SSE stream does not stop the run; reconnect with
`?from_event=` to resume deltas. Validation failures return the same
structured `{"error": {"code", "message"}}` shape as the instant API
(`422`), including request-schema violations (`validation_error`).

## CORS

Allowed origins are configurable via the `NAJDA_CORS_ORIGINS` environment
variable (comma-separated). Default: `http://localhost:5173,http://127.0.0.1:5173`
(local Vite development). Credentials are not allowed.

## Tests

```bash
python -m pytest tests/test_api.py -q
```

API tests execute the real engine (no mocked simulation on success paths)
and verify defaults fidelity, KPI agreement with direct engine runs,
validation, error shapes, serialization strictness, request isolation,
and CORS/OpenAPI behaviour.
