"""FastAPI application entrypoint.

Startup loads the model artifact into memory once (ModelService) rather than
per-request, and creates DB tables if they don't exist yet (a real deploy
runs Alembic migrations separately; this is a convenience for local/dev use
so `uvicorn api.app.main:app` works out of the box against a fresh SQLite
file).
"""

from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from api.app.db.base import Base, engine
from api.app.routes import health, model_info, predict, teams
from api.app.services.model import ModelNotLoadedError, model_service

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("worldcup_predictor")

limiter = Limiter(key_func=get_remote_address)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    try:
        model_service.load()
        logger.info("Model loaded: version=%s", model_service.version)
    except ModelNotLoadedError as e:
        logger.warning("Startup without a loaded model: %s", e)
    yield


app = FastAPI(
    title="World Cup Match Predictor API",
    description="Time-weighted Dixon-Coles + Elo model serving win/draw/loss probabilities and scoreline distributions.",
    version="1.0.0",
    lifespan=lifespan,
)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "https://web-three-rho-38.vercel.app"],
    allow_origin_regex=r"https://web-[a-z0-9]+-rachit-mittals-projects-1ffefed8\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_logging(request: Request, call_next):
    request_id = str(uuid.uuid4())[:8]
    start = time.time()
    response = await call_next(request)
    elapsed_ms = (time.time() - start) * 1000
    logger.info(
        "request_id=%s method=%s path=%s status=%s duration_ms=%.1f",
        request_id,
        request.method,
        request.url.path,
        response.status_code,
        elapsed_ms,
    )
    response.headers["X-Request-ID"] = request_id
    return response


app.include_router(health.router, tags=["health"])
app.include_router(teams.router, tags=["teams"])
app.include_router(predict.router, tags=["predict"])
app.include_router(model_info.router, tags=["model"])
