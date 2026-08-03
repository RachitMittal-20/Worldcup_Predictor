from fastapi import APIRouter, Query

from api.app.schemas import TeamOut
from api.app.services.model import model_service

router = APIRouter()


@router.get("/teams", response_model=list[TeamOut])
def list_teams(
    q: str | None = Query(default=None, description="Filter by substring, case-insensitive"),
) -> list[TeamOut]:
    ratings = model_service.elo_ratings
    if q:
        q_lower = q.lower()
        ratings = [r for r in ratings if q_lower in r["team"].lower()]
    return [
        TeamOut(name=r["team"], elo=r["elo"], matches_played=r["matches_played"]) for r in ratings
    ]
