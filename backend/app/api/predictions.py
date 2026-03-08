from fastapi import APIRouter, Depends, HTTPException
from typing import List
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.db import repository as repo
from app.db.models import Prediction as PredORM
from app.models.schemas import Prediction, PredictionWithMatch, Match as MatchSchema, TeamStats
from app.services.prediction_engine import predict_match
from app.core.cache import cache

router = APIRouter()


def _standing_to_schema(s) -> TeamStats:
    if not s:
        return None
    return TeamStats(
        team=s.team_rel.name, team_code=s.team_rel.code,
        position=s.position, played=s.played, won=s.won, drawn=s.drawn, lost=s.lost,
        goals_for=s.goals_for, goals_against=s.goals_against,
        goal_diff=s.goal_diff, points=s.points, form=s.form_list,
        goals_per_game=s.goals_per_game, conceded_per_game=s.conceded_per_game,
    )


def _pred_orm_to_schema(match, pred_orm: PredORM) -> Prediction:
    return Prediction(
        match_id=match.match_id,
        home_team=match.home_team, away_team=match.away_team,
        home_win_probability=pred_orm.home_win_probability,
        draw_probability=pred_orm.draw_probability,
        away_win_probability=pred_orm.away_win_probability,
        predicted_score=pred_orm.predicted_score or "?-?",
        over25_probability=pred_orm.over25_probability or 0.5,
        btts_probability=pred_orm.btts_probability or 0.5,
        confidence=pred_orm.confidence or 60,
        model_version=pred_orm.model_version or "v1",
        features_used=pred_orm.features_used or 12,
        predicted_result=pred_orm.predicted_result,
        actual_result=pred_orm.actual_result,
        is_correct=pred_orm.is_correct,
        created_at=pred_orm.created_at or datetime.utcnow(),
    )


async def _build_prediction_with_match(db, match) -> PredictionWithMatch:
    home_standing = await repo.get_standing_by_team_code(db, match.home_team_code)
    away_standing = await repo.get_standing_by_team_code(db, match.away_team_code)
    home_stats = _standing_to_schema(home_standing)
    away_stats = _standing_to_schema(away_standing)

    # Use stored prediction if available, otherwise compute on the fly
    pred_orm = match.prediction
    if pred_orm:
        prediction = _pred_orm_to_schema(match, pred_orm)
    else:
        match_schema = MatchSchema(
            match_id=match.match_id, matchday=match.matchday,
            date=match.date, time=match.time,
            home_team=match.home_team, away_team=match.away_team,
            home_team_code=match.home_team_code, away_team_code=match.away_team_code,
            status=match.status,
        )
        prediction = predict_match(match_schema, home_stats, away_stats)

    match_schema_out = MatchSchema(
        match_id=match.match_id, matchday=match.matchday,
        date=match.date, time=match.time,
        home_team=match.home_team, away_team=match.away_team,
        home_team_code=match.home_team_code, away_team_code=match.away_team_code,
        home_goals=match.home_goals, away_goals=match.away_goals,
        status=match.status, venue=match.venue, broadcaster=match.broadcaster,
    )

    return PredictionWithMatch(
        match=match_schema_out, prediction=prediction,
        home_stats=home_stats, away_stats=away_stats,
    )


@router.get("/upcoming", response_model=List[PredictionWithMatch])
async def get_upcoming_predictions(db: AsyncSession = Depends(get_db)):
    cached = cache.get("predictions:upcoming")
    if cached:
        return cached
    matches = await repo.get_upcoming_matches(db)
    results = [await _build_prediction_with_match(db, m) for m in matches]
    cache.set("predictions:upcoming", results, ttl=1800)
    return results


@router.get("/results", response_model=List[PredictionWithMatch])
async def get_prediction_results(db: AsyncSession = Depends(get_db)):
    """Returns finished matches with prediction outcome (correct/wrong)."""
    matches = await repo.get_all_matches(db, status="finished")
    return [await _build_prediction_with_match(db, m) for m in matches]


@router.get("/{match_id}", response_model=PredictionWithMatch)
async def get_prediction(match_id: str, db: AsyncSession = Depends(get_db)):
    match = await repo.get_match_by_id(db, match_id)
    if not match:
        raise HTTPException(404, f"Match {match_id} not found")
    return await _build_prediction_with_match(db, match)
