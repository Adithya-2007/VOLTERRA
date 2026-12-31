"""VOLTERRA FastAPI application entrypoint."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import allocations, analytics, auth, batteries, drivers, requests, simulations, stations
from app.core.config import get_settings
from app.core.errors import register_exception_handlers

settings = get_settings()

app = FastAPI(
    title="VOLTERRA API",
    description="Intelligent Energy Allocation & Mobility Intelligence Platform (HackSmart 2.0 — Battery Smart)",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

register_exception_handlers(app)


@app.get("/health", tags=["Health"])
def health_check():
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "version": "1.0.0",
        "env": settings.APP_ENV,
    }


api_prefix = settings.API_V1_PREFIX
app.include_router(auth.router, prefix=api_prefix)
app.include_router(stations.router, prefix=api_prefix)
app.include_router(batteries.router, prefix=api_prefix)
app.include_router(drivers.router, prefix=api_prefix)
app.include_router(requests.router, prefix=api_prefix)
app.include_router(allocations.router, prefix=api_prefix)
app.include_router(simulations.router, prefix=api_prefix)
app.include_router(analytics.router, prefix=api_prefix)
