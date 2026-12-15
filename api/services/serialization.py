"""Strict JSON serialization for engine results.

Converts dataclasses, tuples, enums and NumPy scalars into plain JSON
values. ``None`` stays ``None`` (JSON null) and non-finite floats are
rejected rather than emitted as NaN/Infinity. Engine objects are never
mutated; event order and KPI names are preserved exactly.
"""

from __future__ import annotations

import dataclasses
import enum
import math


def to_jsonable(obj):
    if obj is None or isinstance(obj, (str, int, bool)):
        return obj
    if isinstance(obj, float):
        if not math.isfinite(obj):
            raise ValueError(f"Non-finite numeric value cannot be serialized: {obj!r}")
        return obj
    if isinstance(obj, enum.Enum):
        return to_jsonable(obj.value)
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return {f.name: to_jsonable(getattr(obj, f.name)) for f in dataclasses.fields(obj)}
    if isinstance(obj, dict):
        return {str(k): to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set, frozenset)):
        return [to_jsonable(v) for v in obj]
    # NumPy scalar types (and similar) expose .item() -> Python scalar.
    if type(obj).__module__.startswith("numpy") and hasattr(obj, "item"):
        return to_jsonable(obj.item())
    raise TypeError(f"Unsupported type for API serialization: {type(obj).__name__}")


def serialize_config(config) -> dict:
    return to_jsonable(config)


def serialize_result(result, kpis: dict) -> dict:
    """Build the API payload for one completed simulation run."""
    return {
        "seed": result.seed,
        "strategy": result.strategy,
        "horizon_minutes": result.horizon,
        "config": to_jsonable(result.config),
        "incident": to_jsonable(result.incident),
        "kpis": to_jsonable(kpis),
        "patients": [
            {
                "patient_id": p.patient_id,
                "priority": p.priority,
                "status": p.status,
                "required_service": p.required_service,
                "assigned_ambulance": p.assigned_ambulance,
                "assigned_hospital": p.assigned_hospital,
                "timestamps": to_jsonable(p.timestamps),
            }
            for p in result.patients
        ],
        "ambulances": to_jsonable(result.ambulance_stats),
        "hospitals": to_jsonable(result.hospital_stats),
        "event_log": [to_jsonable(e) for e in result.event_log],
    }


def serialize_table(table) -> dict:
    return to_jsonable(table)
