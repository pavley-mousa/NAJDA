"""POST /simulations/run — execute one hypothetical simulation scenario.

Handlers are synchronous functions so FastAPI runs them in its threadpool
(the SimPy engine is CPU-bound); simulated timestamps are returned
exactly as the engine produced them.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from api.schemas import SimulationConfigRequest
from api.services.simulation_service import build_config, run_simulation_request
import api.services.simulation_service as service

logger = logging.getLogger(__name__)
router = APIRouter(tags=["simulations"])


def _error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message}})


@router.post("/simulations/run")
def run_simulation(request_body: SimulationConfigRequest, request: Request):
    try:
        build_config(request_body)  # validates; raises ValueError on bad input
    except ValueError as exc:
        return _error(422, "invalid_scenario", str(exc))
    try:
        return service.run_simulation_request(request_body)
    except ValueError as exc:  # defensive: engine validation during run
        return _error(422, "invalid_scenario", str(exc))
    except Exception:
        logger.exception("Simulation execution failed")
        return _error(500, "simulation_failed", "Simulation execution failed.")
