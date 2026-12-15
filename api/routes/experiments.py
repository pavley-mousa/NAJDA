"""Experiment endpoints: independent replications and strategy comparison."""

from __future__ import annotations

import logging

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from api.schemas import CompareRequest, ReplicationsRequest
import api.services.simulation_service as service
from api.services.simulation_service import build_config

logger = logging.getLogger(__name__)
router = APIRouter(tags=["experiments"])


def _error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message}})


@router.post("/experiments/replications")
def run_replications_endpoint(body: ReplicationsRequest):
    try:
        build_config(body.config)
    except ValueError as exc:
        return _error(422, "invalid_scenario", str(exc))
    try:
        return service.run_replications_request(body.config, body.replications)
    except ValueError as exc:
        return _error(422, "invalid_experiment", str(exc))
    except Exception:
        logger.exception("Replication experiment failed")
        return _error(500, "experiment_failed", "Experiment execution failed.")


@router.post("/experiments/compare")
def compare_strategies_endpoint(body: CompareRequest):
    try:
        build_config(body.config)
        if body.strategies is not None:
            # Re-use the service's engine-backed strategy validation.
            from config import STRATEGIES

            unknown = [s for s in body.strategies if s not in STRATEGIES]
            if unknown:
                raise ValueError(
                    f"Unknown allocation strategies {unknown}. Choose from {list(STRATEGIES)}."
                )
    except ValueError as exc:
        return _error(422, "invalid_scenario", str(exc))
    try:
        return service.compare_strategies_request(body.config, body.replications, body.strategies)
    except ValueError as exc:
        return _error(422, "invalid_experiment", str(exc))
    except Exception:
        logger.exception("Strategy comparison failed")
        return _error(500, "experiment_failed", "Experiment execution failed.")
