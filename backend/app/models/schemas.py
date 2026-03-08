from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime


class MatchStatus:
    UPCOMING = "upcoming"
    LIVE = "live"
    FINISHED = "finished"


class Match(BaseModel):
    match_id: str
    matchday: int
    date: Optional[str] = None
    time: Optional[str] = None
    home_team: str
    away_team: str
    home_team_code: str
    away_team_code: str
    home_goals: Optional[int] = None
    away_goals: Optional[int] = None
    status: str = "upcoming"
    venue: Optional[str] = None
    broadcaster: Optional[str] = None


class TeamStats(BaseModel):
    team: str
    team_code: str
    position: int
    played: int
    won: int
    drawn: int
    lost: int
    goals_for: int
    goals_against: int
    goal_diff: int
    points: int
    form: List[str] = []
    goals_per_game: float
    conceded_per_game: float


class Prediction(BaseModel):
    match_id: str
    home_team: str
    away_team: str
    home_win_probability: float
    draw_probability: float
    away_win_probability: float
    predicted_score: str
    over25_probability: float
    btts_probability: float
    confidence: int
    model_version: str
    features_used: int
    predicted_result: Optional[str] = None   # home | draw | away
    actual_result: Optional[str] = None       # filled after match
    is_correct: Optional[bool] = None
    created_at: datetime


class PredictionWithMatch(BaseModel):
    match: Match
    prediction: Prediction
    home_stats: Optional[TeamStats] = None
    away_stats: Optional[TeamStats] = None


class StandingsResponse(BaseModel):
    matchday: int
    updated_at: datetime
    standings: List[TeamStats]
