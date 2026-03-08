"""
Repository layer – all database read/write operations.
Keeps SQL out of API routes and services.
"""
from datetime import datetime
from typing import Optional, List

from sqlalchemy import select, update, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import Match, Team, Standing, Prediction


# ── Teams ─────────────────────────────────────────────────────────────────────

async def get_or_create_team(db: AsyncSession, code: str, name: str) -> Team:
    result = await db.execute(select(Team).where(Team.code == code))
    team = result.scalar_one_or_none()
    if not team:
        team = Team(code=code, name=name)
        db.add(team)
        await db.flush()
    return team


async def get_all_teams(db: AsyncSession) -> List[Team]:
    result = await db.execute(select(Team).order_by(Team.name))
    return result.scalars().all()


# ── Matches ───────────────────────────────────────────────────────────────────

async def upsert_match(db: AsyncSession, data: dict) -> Match:
    """Insert or update a match row. data must contain match_id."""
    result = await db.execute(
        select(Match)
        .options(selectinload(Match.home_team_rel), selectinload(Match.away_team_rel))
        .where(Match.match_id == data["match_id"])
    )
    match = result.scalar_one_or_none()

    home_team = await get_or_create_team(db, data["home_team_code"], data["home_team"])
    away_team = await get_or_create_team(db, data["away_team_code"], data["away_team"])

    if match:
        match.home_goals = data.get("home_goals")
        match.away_goals = data.get("away_goals")
        match.status = data.get("status", match.status)
        match.updated_at = datetime.utcnow()
    else:
        match = Match(
            match_id=data["match_id"],
            matchday=data["matchday"],
            date=data.get("date"),
            time=data.get("time"),
            home_team_id=home_team.id,
            away_team_id=away_team.id,
            status=data.get("status", "upcoming"),
            broadcaster=data.get("broadcaster"),
        )
        db.add(match)
        await db.flush()

    # Ensure FK references are fresh
    match.home_team_id = home_team.id
    match.away_team_id = away_team.id
    return match


async def get_upcoming_matches(db: AsyncSession, matchday: Optional[int] = None) -> List[Match]:
    q = (
        select(Match)
        .options(selectinload(Match.home_team_rel), selectinload(Match.away_team_rel),
                 selectinload(Match.prediction))
        .where(Match.status == "upcoming")
        .order_by(Match.matchday, Match.date, Match.time)
    )
    if matchday:
        q = q.where(Match.matchday == matchday)
    result = await db.execute(q)
    return result.scalars().all()


async def get_all_matches(db: AsyncSession, matchday: Optional[int] = None,
                          status: Optional[str] = None) -> List[Match]:
    q = (
        select(Match)
        .options(selectinload(Match.home_team_rel), selectinload(Match.away_team_rel),
                 selectinload(Match.prediction))
        .order_by(Match.matchday, Match.date, Match.time)
    )
    if matchday:
        q = q.where(Match.matchday == matchday)
    if status:
        q = q.where(Match.status == status)
    result = await db.execute(q)
    return result.scalars().all()


async def get_match_by_id(db: AsyncSession, match_id: str) -> Optional[Match]:
    result = await db.execute(
        select(Match)
        .options(selectinload(Match.home_team_rel), selectinload(Match.away_team_rel),
                 selectinload(Match.prediction))
        .where(Match.match_id == match_id)
    )
    return result.scalar_one_or_none()


# ── Standings ─────────────────────────────────────────────────────────────────

async def upsert_standing(db: AsyncSession, data: dict, matchday: int) -> Standing:
    team = await get_or_create_team(db, data["team_code"], data["team"])
    result = await db.execute(
        select(Standing).where(
            Standing.team_id == team.id,
            Standing.season == "2025/26",
            Standing.matchday == matchday,
        )
    )
    standing = result.scalar_one_or_none()

    form_str = ",".join(data.get("form", []))
    if standing:
        for k in ("position","played","won","drawn","lost","goals_for","goals_against","points"):
            setattr(standing, k, data.get(k, getattr(standing, k)))
        standing.form = form_str
        standing.updated_at = datetime.utcnow()
    else:
        standing = Standing(
            team_id=team.id,
            season="2025/26",
            matchday=matchday,
            position=data.get("position", 0),
            played=data.get("played", 0),
            won=data.get("won", 0),
            drawn=data.get("drawn", 0),
            lost=data.get("lost", 0),
            goals_for=data.get("goals_for", 0),
            goals_against=data.get("goals_against", 0),
            points=data.get("points", 0),
            form=form_str,
        )
        db.add(standing)
    return standing


async def get_latest_standings(db: AsyncSession) -> List[Standing]:
    """Get standings for the most recent matchday."""
    subq = select(func.max(Standing.matchday)).scalar_subquery()
    result = await db.execute(
        select(Standing)
        .options(selectinload(Standing.team_rel))
        .where(Standing.matchday == subq, Standing.season == "2025/26")
        .order_by(Standing.position)
    )
    return result.scalars().all()


async def get_standing_by_team_code(db: AsyncSession, code: str) -> Optional[Standing]:
    subq = select(func.max(Standing.matchday)).scalar_subquery()
    result = await db.execute(
        select(Standing)
        .join(Team)
        .options(selectinload(Standing.team_rel))
        .where(Team.code == code, Standing.matchday == subq, Standing.season == "2025/26")
    )
    return result.scalar_one_or_none()


# ── Predictions ───────────────────────────────────────────────────────────────

async def upsert_prediction(db: AsyncSession, match: Match, pred_data: dict) -> Prediction:
    result = await db.execute(
        select(Prediction).where(Prediction.match_id == match.id)
    )
    pred = result.scalar_one_or_none()

    if pred:
        for k, v in pred_data.items():
            setattr(pred, k, v)
    else:
        pred = Prediction(match_id=match.id, **pred_data)
        db.add(pred)
    return pred


async def evaluate_prediction(db: AsyncSession, match: Match) -> Optional[Prediction]:
    """
    After a match is finished, fill in actual_result and is_correct.
    Called by the daily scheduler.
    """
    if match.home_goals is None or match.away_goals is None:
        return None

    result = await db.execute(
        select(Prediction).where(Prediction.match_id == match.id)
    )
    pred = result.scalar_one_or_none()
    if not pred:
        return None

    # Determine actual result
    if match.home_goals > match.away_goals:
        actual = "home"
    elif match.home_goals < match.away_goals:
        actual = "away"
    else:
        actual = "draw"

    # Determine what we predicted
    probs = {
        "home": pred.home_win_probability,
        "draw": pred.draw_probability,
        "away": pred.away_win_probability,
    }
    predicted = max(probs, key=probs.get)

    total_goals = match.home_goals + match.away_goals
    pred.actual_result = actual
    pred.predicted_result = predicted
    pred.is_correct = actual == predicted
    pred.over25_correct = (total_goals > 2) == (pred.over25_probability >= 0.5)
    pred.btts_correct = (
        (match.home_goals > 0 and match.away_goals > 0) ==
        (pred.btts_probability >= 0.5)
    )
    pred.evaluated_at = datetime.utcnow()
    return pred


async def get_prediction_accuracy(db: AsyncSession) -> dict:
    """Aggregate accuracy stats across all evaluated predictions."""
    result = await db.execute(
        select(
            func.count(Prediction.id).label("total"),
            func.sum(Prediction.is_correct.cast(type_=None)).label("correct"),
            func.avg(Prediction.home_win_probability).label("avg_home_prob"),
        ).where(Prediction.is_correct.isnot(None))
    )
    row = result.one()
    total = row.total or 0
    correct = int(row.correct or 0)
    return {
        "total_evaluated": total,
        "correct": correct,
        "accuracy": round(correct / total * 100, 1) if total else 0.0,
    }
