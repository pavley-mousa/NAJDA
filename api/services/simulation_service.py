"""Adapter between API requests and the existing simulation engine.

No simulation logic lives here: configuration construction starts from
the engine's own ``default_config()``, applies validated overrides, and
re-validates through ``SimulationConfig`` itself. Runs delegate to
``run_simulation`` / ``run_replications`` / ``compare_strategies``.
"""

from __future__ import annotations

import copy
import dataclasses

from config import (
    STRATEGIES,
    AmbulanceConfig,
    DistributionSpec,
    HospitalConfig,
    InventoryItemConfig,
    SimulationConfig,
    default_config,
)
from experiments import compare_strategies, run_replications
from metrics import run_kpis, summarise_samples
from simulation import run_simulation

from api.schemas import SimulationConfigRequest
from api.services.serialization import serialize_result, serialize_table, to_jsonable


def build_config(overrides: SimulationConfigRequest | None) -> SimulationConfig:
    """Deep-copy the engine default config, apply overrides, re-validate.

    Raises ValueError (from SimulationConfig's own validation) for any
    invalid combination; no simulation is started in that case.
    """
    cfg = copy.deepcopy(default_config())
    if overrides is not None:
        data = overrides.model_dump(exclude_none=True)
        for field_name in (
            "arrival_distribution", "triage_time", "treatment_time", "travel_noise",
        ):
            if field_name in data:
                spec = data.pop(field_name)
                setattr(cfg, field_name, DistributionSpec(kind=spec["kind"], params=spec["params"]))
        if "hospitals" in data:
            cfg.hospitals = tuple(
                HospitalConfig(
                    **{**h, "supported_services": tuple(h["supported_services"])}
                )
                for h in data.pop("hospitals")
            )
        if "ambulances" in data:
            cfg.ambulances = tuple(AmbulanceConfig(**a) for a in data.pop("ambulances"))
        if "inventory_items" in data:
            cfg.inventory_items = tuple(
                InventoryItemConfig(**i) for i in data.pop("inventory_items")
            )
        for key, value in data.items():
            setattr(cfg, key, value)
    # Re-run the engine's own validation on the assembled configuration.
    return SimulationConfig(
        **{f.name: getattr(cfg, f.name) for f in dataclasses.fields(SimulationConfig)}
    )


def run_simulation_request(overrides: SimulationConfigRequest | None) -> dict:
    cfg = build_config(overrides)
    result = run_simulation(cfg)
    return serialize_result(result, run_kpis(result))


_AGGREGATE_KEYS = (
    "mean_response_time",
    "mean_system_time",
    "mean_ambulance_wait",
    "mean_triage_wait",
    "mean_treatment_wait",
    "mean_ambulance_util",
    "completed",
    "unallocated",
    "total_stockout_units",
)


def run_replications_request(
    overrides: SimulationConfigRequest | None, replications: int
) -> dict:
    cfg = build_config(overrides)
    results = run_replications(cfg, replications)
    kpis = [run_kpis(r) for r in results]
    aggregate = {
        key: to_jsonable(
            summarise_samples(key, [float(k[key]) for k in kpis])
        )
        for key in _AGGREGATE_KEYS
    }
    return {
        "seeds": [cfg.seed + i for i in range(replications)],
        "replications": kpis,
        "aggregate": aggregate,
    }


def compare_strategies_request(
    overrides: SimulationConfigRequest | None,
    replications: int,
    strategies: list[str] | None,
) -> dict:
    cfg = build_config(overrides)
    if strategies is not None:
        unknown = [s for s in strategies if s not in STRATEGIES]
        if unknown:
            raise ValueError(f"Unknown allocation strategies {unknown}. Choose from {list(STRATEGIES)}.")
    tables = compare_strategies(replications=replications, base_config=cfg)
    if strategies is not None:
        tables = [t for t in tables if t.strategy in strategies]
    return {"tables": [serialize_table(t) for t in tables]}
