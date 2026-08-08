from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import Base, engine
from app.routers import requests as requests_router
from app.routers import auth as auth_router

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Service.Hub API",
    description="Core service-request flow: customer request -> provider accept -> status tracking.",
    version="0.1.0",
)

# TODO before production: lock this down to your real frontend origin(s).
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router.router)
app.include_router(requests_router.router)


@app.get("/health")
async def health_check():
    return {"status": "ok"}
