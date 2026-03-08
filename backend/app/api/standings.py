from fastapi import APIRouter, Depends, BackgroundTasks
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.db import repository as repo
from app.models.schemas import StandingsResponse, TeamStats
from app.core.cache import cache
from app.jobs.scheduler import sync_standings

router = APIRouter()


@router.get("", response_model=StandingsResponse)
async def get_standings(db: AsyncSession = Depends(get_db)):
    cached = cache.get("standings:response")
    if cached:
        return cached

    rows = await repo.get_latest_standings(db)
    matchday = rows[0].matchday if rows else 28
    standings = [
        TeamStats(
            team=r.team_rel.name, team_code=r.team_rel.code,
            position=r.position, played=r.played, won=r.won, drawn=r.drawn, lost=r.lost,
            goals_for=r.goals_for, goals_against=r.goals_against,
            goal_diff=r.goal_diff, points=r.points, form=r.form_list,
            goals_per_game=r.goals_per_game, conceded_per_game=r.conceded_per_game,
        )
        for r in rows
    ]
    response = StandingsResponse(matchday=matchday, updated_at=datetime.utcnow(), standings=standings)
    cache.set("standings:response", response, ttl=3600)
    return response


@router.post("/refresh")
async def refresh(background_tasks: BackgroundTasks):
    background_tasks.add_task(sync_standings)
    cache.invalidate("standings:response")
    return {"message": "Standings sync triggered"}
