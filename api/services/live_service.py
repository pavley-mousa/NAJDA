"""Paced live execution of the existing SimPy engine.

A ``LiveRun`` owns one engine world built by
``simulation.build_engine_world`` and advances it with ``env.step()`` —
the same stepping ``Environment.run`` performs internally — from a
dedicated thread. Between steps the thread sleeps for
``delta_sim_minutes / speed`` real seconds, so playback speed changes
only wall-clock pacing, never event order or calculations: at any speed
the stepped execution is the identical sequence of SimPy activations as
the instant ``env.run(until=horizon)`` path, and the final payload is
built by the same ``finalize_simulation`` + ``serialize_result`` used by
``POST /simulations/run``.

Pause stops stepping (the environment simply does not advance);
resume continues from the exact same activation; cancel wakes the
thread, which exits without finalizing and leaves no orphan process.
Snapshots serialize the *current* live objects (patients released so
far, ambulance/hospital states, event log so far, and KPIs computed on
that partial state by the same ``metrics.run_kpis``) — nothing is
fabricated or predicted.
"""

from __future__ import annotations

import logging
import math
import threading
import time
import uuid

from config import SimulationConfig
from metrics import run_kpis
from simulation import (
    SimulationResult,
    _effective_busy_time,
    build_engine_world,
    finalize_simulation,
)

from api.services.serialization import serialize_result, to_jsonable

logger = logging.getLogger(__name__)

# Live lifecycle states streamed to clients.
RUNNING = "running"
PAUSED = "paused"
COMPLETED = "completed"
FAILED = "failed"
CANCELLED = "cancelled"


class LiveRun:
    """One paced execution of the existing engine for one configuration."""

    def __init__(self, config: SimulationConfig, speed: float = 1.0) -> None:
        if speed <= 0:
            raise ValueError("speed must be positive (simulated minutes per real second).")
        self.session_id = uuid.uuid4().hex
        self.config = config
        self.env, self.world, self.incident, self.patients = build_engine_world(config)
        self._speed = float(speed)
        self._lock = threading.Lock()
        self._resume_event = threading.Event()
        self._resume_event.set()  # set = not paused
        self._cancel_event = threading.Event()
        self._status = RUNNING
        self._error: str | None = None
        self._result_payload: dict | None = None
        self._thread = threading.Thread(
            target=self._run_loop, name=f"najda-live-{self.session_id[:8]}", daemon=True
        )

    # -- lifecycle -----------------------------------------------------
    def start(self) -> "LiveRun":
        self._thread.start()
        return self

    @property
    def thread(self) -> threading.Thread:
        return self._thread

    @property
    def status(self) -> str:
        with self._lock:
            return self._status

    @property
    def speed(self) -> float:
        with self._lock:
            return self._speed

    def set_speed(self, speed: float) -> None:
        if speed <= 0:
            raise ValueError("speed must be positive (simulated minutes per real second).")
        with self._lock:
            self._speed = float(speed)

    def pause(self) -> None:
        with self._lock:
            if self._status == RUNNING:
                self._status = PAUSED
        self._resume_event.clear()

    def resume(self) -> None:
        with self._lock:
            if self._status == PAUSED:
                self._status = RUNNING
        self._resume_event.set()

    def cancel(self) -> None:
        self._cancel_event.set()
        self._resume_event.set()  # wake a paused pacing wait immediately
        with self._lock:
            if self._status in (RUNNING, PAUSED):
                self._status = CANCELLED

    # -- execution -----------------------------------------------------
    def _run_loop(self) -> None:
        horizon = self.config.horizon_minutes
        try:
            while not self._cancel_event.is_set():
                if not self._resume_event.is_set():
                    self._resume_event.wait(timeout=0.05)
                    continue
                with self._lock:
                    if self._status == CANCELLED:
                        return
                    next_time = self.env.peek()
                    # Match Environment.run(until=horizon) exactly: events
                    # scheduled strictly before the horizon are processed;
                    # events at/after it are not.
                    if math.isinf(next_time) or next_time >= horizon:
                        break
                    previous = self.env.now
                    self.env.step()
                    delta = self.env.now - previous
                self._pace(delta)
            if self._cancel_event.is_set():
                return  # status already CANCELLED via cancel()
            # Advance the clock to the horizon exactly like env.run(until=…)
            # (remaining scheduled events are beyond the horizon), then
            # finalize through the identical instant-path code.
            with self._lock:
                if self.env.now < horizon:
                    self.env.run(until=horizon)
                result = finalize_simulation(
                    self.env, self.world, self.incident, self.patients, self.config
                )
                self._result_payload = serialize_result(result, run_kpis(result))
                self._status = COMPLETED
        except Exception:  # engine failure: surface, never fabricate a result
            logger.exception("Live simulation failed")
            with self._lock:
                self._status = FAILED
                self._error = "Live simulation execution failed."

    def _pace(self, delta_sim_minutes: float) -> None:
        """Sleep delta/speed real seconds, honouring pause/cancel/speed."""
        remaining = float(delta_sim_minutes)
        while remaining > 1e-12 and not self._cancel_event.is_set():
            if not self._resume_event.is_set():
                self._resume_event.wait(timeout=0.05)
                continue
            speed = self.speed
            slice_sim = min(remaining, 0.05 * speed)  # at most ~50 ms slices
            time.sleep(slice_sim / speed)
            remaining -= slice_sim

    # -- snapshots -----------------------------------------------------
    def _hospital_stats_snapshot(self, hospital) -> dict:
        cfg = hospital.config
        elapsed = max(self.env.now, 1e-9)
        return {
            "name": cfg.name,
            "supported_services": list(cfg.supported_services),
            "completed": len(hospital.completed_patients),
            "triage_queue": hospital.triage_queue_length(),
            "treatment_queue": hospital.treatment_queue_length(),
            "busy_doctors": hospital.busy_doctors(),
            "available_doctors": cfg.doctors - hospital.busy_doctors(),
            "available_spaces": cfg.treatment_spaces - hospital.occupied_treatment_spaces(),
            # Live utilization since start (final payload uses the horizon).
            "utilization": hospital.utilization(elapsed),
            "inventory": [s.__dict__ for s in hospital.inventory.snapshots()],
            "x": cfg.x,
            "y": cfg.y,
            "doctors": cfg.doctors,
            "treatment_spaces": cfg.treatment_spaces,
            "triage_staff": cfg.triage_staff,
        }

    def _ambulance_stats_snapshot(self) -> list[dict]:
        elapsed = max(self.env.now, 1e-9)
        stats = []
        for a in self.world.ambulances:
            busy = _effective_busy_time(a, self.env.now, self.config.horizon_minutes)
            stats.append(
                {
                    "ambulance_id": a.ambulance_id,
                    "status": a.status,
                    "x": a.x,
                    "y": a.y,
                    "base_hospital_id": a.config.base_hospital_id,
                    "trips": a.trips,
                    "busy_time": busy,
                    "utilization": busy / elapsed,
                }
            )
        return stats

    def snapshot(self, from_event: int = 0) -> dict:
        """Current live state; ``run`` mirrors the instant-run payload shape
        for the state reached so far (``event_log`` truncated at ``from_event``
        in ``new_events``; the full log-so-far rides in ``run.event_log``)."""
        with self._lock:
            hospital_stats = {
                hid: self._hospital_stats_snapshot(h)
                for hid, h in self.world.hospitals.items()
            }
            partial = SimulationResult(
                config=self.config,
                incident=self.incident,
                patients=list(self.patients),
                event_log=list(self.world.event_log),
                hospital_stats=hospital_stats,
                ambulance_stats=self._ambulance_stats_snapshot(),
                horizon=self.config.horizon_minutes,
                seed=self.config.seed,
                strategy=self.config.allocation_strategy,
            )
            payload = serialize_result(partial, run_kpis(partial)) if self._status != COMPLETED else self._result_payload
            if payload is None:
                payload = serialize_result(partial, run_kpis(partial))
            now = float(self.env.now)
            total_events = len(self.world.event_log) if self._status != COMPLETED else len(payload["event_log"])
            horizon = float(self.config.horizon_minutes)
            return {
                "session_id": self.session_id,
                "status": self._status,
                "error": self._error,
                "sim_time": now if self._status != COMPLETED else horizon,
                "progress_pct": 100.0 if self._status == COMPLETED else min(100.0, 100.0 * now / horizon),
                "speed": self._speed,
                "horizon_minutes": horizon,
                "next_from": total_events,
                "new_events": payload["event_log"][from_event:total_events] if self._status != COMPLETED else payload["event_log"][from_event:],
                "run": payload,
            }

    @property
    def result_payload(self) -> dict | None:
        with self._lock:
            return self._result_payload


class LiveRunManager:
    """Registry of live sessions. Deleting a session cancels its thread
    and joins it (bounded), so no orphan execution survives a reset."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._sessions: dict[str, LiveRun] = {}

    def create(self, config: SimulationConfig, speed: float) -> LiveRun:
        run = LiveRun(config, speed).start()
        with self._lock:
            self._sessions[run.session_id] = run
        return run

    def get(self, session_id: str) -> LiveRun | None:
        with self._lock:
            return self._sessions.get(session_id)

    def delete(self, session_id: str) -> LiveRun | None:
        with self._lock:
            run = self._sessions.pop(session_id, None)
        if run is not None:
            run.cancel()
            run.thread.join(timeout=5.0)
        return run


live_manager = LiveRunManager()
