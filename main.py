"""
GrowthPilot AI — CRM Backend
FastAPI application serving 6 core features for the Xeno internship demo.
"""
from __future__ import annotations

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from routes.api import router

app = FastAPI(
    title="GrowthPilot AI",
    description=(
        "AI-native CRM backend for GrowthPilot. "
        "Powers opportunity detection, audience building, campaign simulation, "
        "live delivery tracking, analytics, and AI post-mortem analysis."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS — reads from ALLOWED_ORIGINS env var (comma-separated) in production.
# Falls back to localhost for local development.
_raw_origins = os.getenv(
    "ALLOWED_ORIGINS",
    "http://localhost:3000,http://127.0.0.1:3000",
)
ALLOWED_ORIGINS = [o.strip() for o in _raw_origins.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount all routes
app.include_router(router)


@app.get("/health", tags=["Health"])
async def health():
    return {"status": "ok", "service": "growthpilot-backend", "version": "1.0.0"}

