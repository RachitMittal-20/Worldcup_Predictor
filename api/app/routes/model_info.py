from fastapi import APIRouter, HTTPException

from api.app.schemas import ModelInfoResponse
from api.app.services.model import model_service

router = APIRouter()


@router.get("/model/info", response_model=ModelInfoResponse)
def model_info() -> ModelInfoResponse:
    if not model_service.loaded:
        raise HTTPException(status_code=503, detail="Model not loaded")
    meta = model_service.metadata()
    return ModelInfoResponse(
        version=meta["version"],
        train_cutoff=meta["train_cutoff"],
        n_train_matches=meta["n_train_matches"],
        n_teams=meta["n_teams"],
        rho=meta["rho"],
        home_advantage=meta["home_advantage"],
        backtest_log_loss=None,
        backtest_brier=None,
        backtest_accuracy=None,
    )
