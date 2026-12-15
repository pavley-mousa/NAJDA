"""Engine-defaults endpoint: values are read from the actual engine."""

from __future__ import annotations

from fastapi import APIRouter

from config import PRIORITIES, SERVICES, STRATEGIES, default_config

from api.services.serialization import to_jsonable

router = APIRouter(tags=["simulation configuration"])

# Distribution kinds accepted by probability.sample_distribution (engine).
_DISTRIBUTION_KINDS = [
    "deterministic", "bernoulli", "binomial", "poisson", "geometric",
    "exponential", "uniform", "triangular", "normal",
]


@router.get("/simulations/defaults")
def simulation_defaults() -> dict:
    return {
        "config": to_jsonable(default_config()),
        "allocation_strategies": list(STRATEGIES),
        "dispatch_policy": {
            "mode": "fixed_engine_policy",
            "description": (
                "Simulated dispatch is engine-fixed: critical patients are "
                "assigned before high, then normal; FIFO within a priority. "
                "It is not a configurable request field."
            ),
        },
        "priorities": list(PRIORITIES),
        "services": list(SERVICES),
        "distribution_kinds": _DISTRIBUTION_KINDS,
        "validation": {
            "seed": "integer",
            "patient_count": "integer >= 1",
            "horizon_minutes": "number > 0",
            "ambulance_speed_km_per_min": "number > 0",
            "pickup_minutes": "number >= 0",
            "incident_report_time": "number >= 0",
        },
    }
