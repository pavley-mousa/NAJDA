"""NAJDA Simulation API application factory.

A thin FastAPI adapter over the existing SimPy engine: it validates
hypothetical scenario configurations, invokes the engine, and serializes
completed simulated results. It performs no real-world emergency
operations of any kind.

Run locally:  uvicorn api.main:app --reload --port 8000
"""

from __future__ import annotations

import os

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from api.routes import config as config_routes
from api.routes import experiments as experiment_routes
from api.routes import health as health_routes
from api.routes import live as live_routes
from api.routes import simulations as simulation_routes

_API_DESCRIPTION = (
    "Simulation API for hypothetical emergency-response scenarios. "
    "All patients, incidents, ambulances, hospitals and locations are "
    "simulated entities; all timestamps are simulated time. This API "
    "does not receive real emergency calls, dispatch real ambulances, "
    "track locations, or connect to real hospitals."
)


def _cors_origins() -> list[str]:
    raw = os.environ.get(
        "NAJDA_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    )
    return [o.strip() for o in raw.split(",") if o.strip()]


def create_app() -> FastAPI:
    app = FastAPI(
        title="NAJDA Simulation API",
        description=_API_DESCRIPTION,
        version="1.0.0",
    )
    @app.exception_handler(RequestValidationError)
    async def _validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        message = "; ".join(
            ". ".join(str(part) for part in err["loc"] if part != "body") + ": " + err["msg"]
            if err.get("loc")
            else err["msg"]
            for err in exc.errors()
        )
        return JSONResponse(
            status_code=422,
            content={"error": {"code": "validation_error", "message": message or "Request validation failed."}},
        )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=_cors_origins(),
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["*"],
    )
    app.include_router(health_routes.router)
    app.include_router(config_routes.router, prefix="/api/v1")
    app.include_router(simulation_routes.router, prefix="/api/v1")
    app.include_router(live_routes.router, prefix="/api/v1")
    app.include_router(experiment_routes.router, prefix="/api/v1")
    return app


app = create_app()
