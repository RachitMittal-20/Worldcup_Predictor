import time

from fastapi import APIRouter

from api.app.schemas import HealthResponse
from api.app.services.model import model_service

router = APIRouter()
_start_time = time.time()


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(
        status="ok" if model_service.loaded else "degraded (model not loaded)",
        model_version=model_service.version if model_service.loaded else None,
        uptime_seconds=round(time.time() - _start_time, 1),
    )
