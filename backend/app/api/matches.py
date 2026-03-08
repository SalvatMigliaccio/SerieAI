from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.db import repository as repo
from app.models.schemas import Match as MatchSchema
from app.core.cache import cache
from app.jobs.scheduler import sync_matches_and_results

router = APIRouter()


def _to_schema(m) -> MatchSchema:
    return MatchSchema(
        match_id=m.match_id, matchday=m.matchday, date=m.date, time=m.time,
        home_team=m.home_team, away_team=m.away_team,
        home_team_code=m.home_team_code, away_team_code=m.away_team_code,
        home_goals=m.home_goals, away_goals=m.away_goals,
        status=m.status, venue=m.venue, broadcaster=m.broadcaster,
    )


@router.get("/upcoming", response_model=List[MatchSchema])
async def get_upcoming(matchday: Optional[int] = Query(None), db: AsyncSession = Depends(get_db)):
    return [_to_schema(m) for m in await repo.get_upcoming_matches(db, matchday)]


@router.get("/all", response_model=List[MatchSchema])
async def get_all(matchday: Optional[int] = Query(None), status: Optional[str] = Query(None), db: AsyncSession = Depends(get_db)):
    return [_to_schema(m) for m in await repo.get_all_matches(db, matchday, status)]


@router.get("/{match_id}", response_model=MatchSchema)
async def get_one(match_id: str, db: AsyncSession = Depends(get_db)):
    m = await repo.get_match_by_id(db, match_id)
    if not m:
        raise HTTPException(404, f"Match {match_id} not found")
    return _to_schema(m)


@router.post("/refresh")
async def refresh(background_tasks: BackgroundTasks):
    background_tasks.add_task(sync_matches_and_results)
    cache.invalidate("matches:all")
    return {"message": "Sync triggered"}
