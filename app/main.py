"""
main.py

Purpose:
--------
Main entry point of the Auto-Analyst system.

This file bootstraps the entire backend application.

Responsibilities:
-----------------
1. Create FastAPI application
2. Register API routes
3. Attach security dependencies
4. Configure middleware
5. Manage startup/shutdown lifecycle
6. Initialize global services

Architecture Role:
------------------
main.py acts as the application container.

It connects:
- Edge layer
- Security layer
- API routes
- Middleware
- Future AI orchestration systems

Flow:
-----
Client Request
    ↓
FastAPI App
    ↓
Security Layers
    ├── Rate Limiter
    └── API Authentication
    ↓
Gateway Router
    ↓
Orchestrator (future)
    ↓
AI Agents / Vector DB / LLMs
"""

import logging
import os

from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware

# =====================================
# Edge Layer Imports
# =====================================
#
# Gateway:
# Main API entry routes
#
from edge.gateway import router as gateway_router

#
# Rate Limiter:
# Prevents API abuse/spam
#
from edge.rate_limiter import check_rate_limit

#
# Authentication:
# Validates API keys
#
from edge.auth import verify_api_key


# =====================================
# Configure Logging
# =====================================
#
# Logging helps monitor:
# - server activity
# - errors
# - debugging
# - request tracing
#
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


# =====================================
# Application Lifecycle Manager
# =====================================
#
# Modern FastAPI lifecycle handler.
#
# Replaces:
# @app.on_event("startup")
# @app.on_event("shutdown")
#
# Better for:
# - database connections
# - Redis connections
# - model loading
# - async resources
#
@asynccontextmanager
async def lifespan(app: FastAPI):

    # =================================
    # Startup Logic
    # =================================
    logger.info("Auto-Analyst server started")

    #
    # Future startup tasks:
    #
    # - connect Redis
    # - initialize vector DB
    # - preload ML models
    # - initialize orchestrator
    # - warm caches
    #

    yield

    # =================================
    # Shutdown Logic
    # =================================
    logger.info("Auto-Analyst server stopped")

    #
    # Future cleanup:
    #
    # - close DB connections
    # - flush logs
    # - cleanup workers
    # - save checkpoints
    #


# =====================================
# Create FastAPI Application
# =====================================
#
# Central API application object.
#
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
    description="Multi-Agent Research & Decision System",
    version="1.0.0",
    lifespan=lifespan
)


# =====================================
# CORS Middleware
# =====================================
#
# Allows frontend applications
# to communicate with backend.
#
# Example:
# React frontend → FastAPI backend
#
# IMPORTANT:
# -----------
# In production:
# Replace "*" with actual frontend domain.
#
app.add_middleware(
    CORSMiddleware,

    allow_origins=CORS_ALLOW_ORIGINS,

    allow_credentials=True,

    allow_methods=["*"],

    allow_headers=["*"],
)


# =====================================
# Root Route
# =====================================
#
# Basic health/status endpoint.
#
# Useful for:
# - uptime monitoring
# - testing deployment
# - load balancer checks
#
@app.get("/")

async def root():

    return {
        "message": "Auto-Analyst API is running",
        "status": "healthy"
    }


# =====================================
# Register Gateway Routes
# =====================================
#
# include_router() mounts all routes
# from gateway.py into the app.
#
# Dependencies:
# -------------
# These run BEFORE every gateway request.
#
# Request Flow:
# -------------
#
# Client Request
#     ↓
# Rate Limiter
#     ↓
# Authentication
#     ↓
# Gateway Route
#
app.include_router(

    gateway_router,

    # API route prefix
    #
    # Final endpoint:
    # /api/v1/analyze
    #
    prefix="/api/v1",

    # Route grouping in Swagger docs
    tags=["Gateway"],

    # Global dependencies
    #
    # Applied to ALL gateway routes.
    #
    dependencies=[

        # Prevent request spam
        Depends(check_rate_limit),

        # Verify API key
        Depends(verify_api_key)
    ]
)


# =====================================
# Future Architecture Expansion
# =====================================
#
# Later you may register:
#
# app.include_router(agent_router)
# app.include_router(admin_router)
# app.include_router(metrics_router)
#
# Example:
#
# /api/v1/agents
# /api/v1/admin
# /api/v1/metrics
#