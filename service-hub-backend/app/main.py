import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import Base, engine
from app.routers import requests as requests_router
from app.routers import auth as auth_router
from app.routers import admin as admin_router

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Service.Hub API",
    description="Core service-request flow: customer request -> provider accept -> status tracking.",
    version="0.1.0",
)

# ALLOWED_ORIGINS: comma-separated list of frontend URLs allowed to call this
# API, e.g. "https://service-hub.vercel.app,http://localhost:3000". Falls
# back to localhost-only if unset, so a forgotten env var fails safe (blocks
# everyone) rather than fails open (allows everyone, the old "*" default).
_origins_env = os.getenv("ALLOWED_ORIGINS", "http://localhost:3000")
ALLOWED_ORIGINS = [o.strip() for o in _origins_env.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response

app.include_router(auth_router.router)
app.include_router(requests_router.router)
app.include_router(admin_router.router)


@app.get("/health")
async def health_check():
    return {"status": "ok"}
