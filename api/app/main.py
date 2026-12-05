"""FastAPI application entrypoint.

Startup loads the model artifact into memory once (ModelService) rather than
per-request, and creates DB tables if they don't exist yet (a real deploy
runs Alembic migrations separately; this is a convenience for local/dev use
so `uvicorn api.app.main:app` works out of the box against a fresh SQLite
file).

The database is treated as optional infrastructure: predictions are served
from the in-memory model, and the DB only stores a log of them. If the DB is
unreachable at startup (for example, a free-tier Postgres that has expired),
the API logs a warning and keeps serving instead of exiting -- a dead logging
table must never take the whole service down.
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
from sqlalchemy.exc import SQLAlchemyError

from api.app.db.base import Base, engine
from api.app.routes import health, model_info, predict, teams
from api.app.services.model import ModelNotLoadedError, model_service

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("worldcup_predictor")

limiter = Limiter(key_func=get_remote_address)  # per-IP rate limiting, used by the routes

# Browser origins allowed to call the API: local dev, the two production
# hostnames of the Vercel frontend, and any of its preview deployments.
ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "https://web-three-rho-38.vercel.app",  # original Vercel hostname (kept so old links work)
    "https://worldcup-predictor-rachit.vercel.app",  # current public hostname
]
# Vercel preview URLs look like <project>-<hash>-<team>.vercel.app; the project
# was renamed from "web" to "worldcup-predictor", so both prefixes are accepted.
ALLOWED_ORIGIN_REGEX = (
    r"https://(web|worldcup-predictor)-[a-z0-9]+-rachit-mittals-projects-1ffefed8\.vercel\.app"
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 1. Database tables (optional): failure is logged, not fatal.
    app.state.db_available = True
    try:
        Base.metadata.create_all(bind=engine)
    except SQLAlchemyError as e:
        app.state.db_available = False
        logger.warning("Database unavailable at startup, prediction logging disabled: %s", e)

    # 2. Model artifact (required to serve predictions; /health reports if missing).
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
    allow_origins=ALLOWED_ORIGINS,
    allow_origin_regex=ALLOWED_ORIGIN_REGEX,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_logging(request: Request, call_next):
    # Short request id, echoed in the X-Request-ID header so a browser error can be matched to a log line.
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
