"""
SQLAlchemy ORM models – all tables for the SerieAI platform.
"""
from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Float, Boolean,
    DateTime, ForeignKey, Text, UniqueConstraint, Index,
)
from sqlalchemy.orm import relationship
from app.db.database import Base


class Team(Base):
    __tablename__ = "teams"

    id = Column(Integer, primary_key=True)
    code = Column(String(10), unique=True, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    city = Column(String(100))
    stadium = Column(String(100))
    founded = Column(Integer)
    created_at = Column(DateTime, default=datetime.utcnow)

    matches_home = relationship("Match", foreign_keys="Match.home_team_id", back_populates="home_team_rel")
    matches_away = relationship("Match", foreign_keys="Match.away_team_id", back_populates="away_team_rel")
    standings = relationship("Standing", back_populates="team_rel")


class Match(Base):
    __tablename__ = "matches"

    id = Column(Integer, primary_key=True)
    match_id = Column(String(50), unique=True, nullable=False, index=True)
    matchday = Column(Integer, nullable=False, index=True)
    season = Column(String(10), default="2025/26")
    date = Column(String(20))
    time = Column(String(10))
    home_team_id = Column(Integer, ForeignKey("teams.id"), nullable=False)
    away_team_id = Column(Integer, ForeignKey("teams.id"), nullable=False)
    home_goals = Column(Integer)
    away_goals = Column(Integer)
    status = Column(String(20), default="upcoming", index=True)   # upcoming | live | finished
    venue = Column(String(100))
    broadcaster = Column(String(50))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    home_team_rel = relationship("Team", foreign_keys=[home_team_id], back_populates="matches_home")
    away_team_rel = relationship("Team", foreign_keys=[away_team_id], back_populates="matches_away")
    prediction = relationship("Prediction", back_populates="match_rel", uselist=False)

    __table_args__ = (
        Index("ix_matches_matchday_status", "matchday", "status"),
    )

    @property
    def home_team_code(self):
        return self.home_team_rel.code if self.home_team_rel else ""

    @property
    def away_team_code(self):
        return self.away_team_rel.code if self.away_team_rel else ""

    @property
    def home_team(self):
        return self.home_team_rel.name if self.home_team_rel else ""

    @property
    def away_team(self):
        return self.away_team_rel.name if self.away_team_rel else ""


class Standing(Base):
    __tablename__ = "standings"

    id = Column(Integer, primary_key=True)
    team_id = Column(Integer, ForeignKey("teams.id"), nullable=False)
    season = Column(String(10), default="2025/26")
    matchday = Column(Integer, nullable=False)
    position = Column(Integer)
    played = Column(Integer, default=0)
    won = Column(Integer, default=0)
    drawn = Column(Integer, default=0)
    lost = Column(Integer, default=0)
    goals_for = Column(Integer, default=0)
    goals_against = Column(Integer, default=0)
    points = Column(Integer, default=0)
    form = Column(String(20), default="")   # e.g. "W,D,W,L,W"
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    team_rel = relationship("Team", back_populates="standings")

    __table_args__ = (
        UniqueConstraint("team_id", "season", "matchday", name="uq_standing_team_season_md"),
    )

    @property
    def goals_per_game(self) -> float:
        return round(self.goals_for / self.played, 2) if self.played else 0.0

    @property
    def conceded_per_game(self) -> float:
        return round(self.goals_against / self.played, 2) if self.played else 0.0

    @property
    def form_list(self):
        return [r for r in self.form.split(",") if r] if self.form else []

    @property
    def goal_diff(self) -> int:
        return self.goals_for - self.goals_against


class Prediction(Base):
    __tablename__ = "predictions"

    id = Column(Integer, primary_key=True)
    match_id = Column(Integer, ForeignKey("matches.id"), unique=True, nullable=False, index=True)
    home_win_probability = Column(Float, nullable=False)
    draw_probability = Column(Float, nullable=False)
    away_win_probability = Column(Float, nullable=False)
    predicted_score = Column(String(10))
    over25_probability = Column(Float)
    btts_probability = Column(Float)
    confidence = Column(Integer)
    model_version = Column(String(50), default="rule-based-v1.0")
    features_used = Column(Integer, default=12)

    # Result tracking (filled after the match is played)
    actual_result = Column(String(5))           # "home" | "draw" | "away"
    predicted_result = Column(String(5))        # "home" | "draw" | "away"
    is_correct = Column(Boolean)
    over25_correct = Column(Boolean)
    btts_correct = Column(Boolean)

    created_at = Column(DateTime, default=datetime.utcnow)
    evaluated_at = Column(DateTime)

    match_rel = relationship("Match", back_populates="prediction")
