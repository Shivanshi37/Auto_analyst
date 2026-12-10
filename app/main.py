"""
Entry point of the Auto-Analyst backend.

Creates the FastAPI application, configures CORS, and mounts the
gateway routes under /api/v1 behind the rate limiter and the API-key
check.

    request
      -> rate limiter        (edge/rate_limiter.py)
      -> API-key check       (edge/auth.py)
      -> gateway routes      (edge/gateway.py)
      -> orchestrator        (app/layer6_orchestrator/orchestrator.py)
"""

import logging
import os

from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware

from edge.gateway import router as gateway_router
from edge.rate_limiter import check_rate_limit
from edge.auth import verify_api_key

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Auto-Analyst server started")

    yield

    logger.info("Auto-Analyst server stopped")


# Browser origins allowed to call the API. A wildcard together with
# credentials would let any website call the API from a visitor's
# browser, so the list is explicit and configurable.
CORS_ALLOW_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ALLOW_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if origin.strip()
]

app = FastAPI(
    title="Auto-Analyst",
    description="Document question answering with claim verification",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ALLOW_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    return {
        "message": "Auto-Analyst API is running",
        "status": "healthy"
    }


# The rate limiter and the API-key check run before every gateway route.
app.include_router(
    gateway_router,
    prefix="/api/v1",
    tags=["Gateway"],
    dependencies=[
        Depends(check_rate_limit),
        Depends(verify_api_key)
    ]
)
