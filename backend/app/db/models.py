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


class Player(Base):
    """Giocatori con statistiche e forma."""
    __tablename__ = "players"

    id = Column(Integer, primary_key=True)
    external_id = Column(String(50), unique=True, index=True)  # ID da API esterna
    name = Column(String(100), nullable=False)
    team_id = Column(Integer, ForeignKey("teams.id"), nullable=False)
    position = Column(String(20))  # GK, DEF, MID, FWD
    number = Column(Integer)
    age = Column(Integer)
    nationality = Column(String(50))
    
    # Statistiche stagione corrente
    appearances = Column(Integer, default=0)
    goals = Column(Integer, default=0)
    assists = Column(Integer, default=0)
    yellow_cards = Column(Integer, default=0)
    red_cards = Column(Integer, default=0)
    minutes_played = Column(Integer, default=0)
    
    # Rating e forma
    average_rating = Column(Float)  # Media voto ultime partite
    form_rating = Column(Float)     # Forma ultimi 5 match
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    team_rel = relationship("Team", backref="players")
    injuries = relationship("Injury", back_populates="player_rel")
    suspensions = relationship("Suspension", back_populates="player_rel")


class Injury(Base):
    """Infortuni giocatori."""
    __tablename__ = "injuries"

    id = Column(Integer, primary_key=True)
    player_id = Column(Integer, ForeignKey("players.id"), nullable=False, index=True)
    injury_type = Column(String(100))  # es. "Hamstring", "Knee"
    severity = Column(String(20))      # minor | moderate | major
    start_date = Column(DateTime, nullable=False)
    expected_return = Column(DateTime)
    actual_return = Column(DateTime)
    status = Column(String(20), default="active", index=True)  # active | recovered
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    player_rel = relationship("Player", back_populates="injuries")


class Suspension(Base):
    """Squalifiche giocatori."""
    __tablename__ = "suspensions"

    id = Column(Integer, primary_key=True)
    player_id = Column(Integer, ForeignKey("players.id"), nullable=False, index=True)
    reason = Column(String(200))  # es. "2 Yellow Cards", "Red Card"
    matches_banned = Column(Integer, nullable=False)
    matches_served = Column(Integer, default=0)
    start_matchday = Column(Integer, nullable=False)
    end_matchday = Column(Integer)
    status = Column(String(20), default="active", index=True)  # active | completed
    
    created_at = Column(DateTime, default=datetime.utcnow)

    player_rel = relationship("Player", back_populates="suspensions")


class MatchResult(Base):
    """Risultati dettagliati partite finite (con statistiche extra)."""
    __tablename__ = "match_results"

    id = Column(Integer, primary_key=True)
    match_id = Column(Integer, ForeignKey("matches.id"), unique=True, nullable=False, index=True)
    
    # Statistiche aggiuntive
    home_possession = Column(Integer)  # Percentuale
    away_possession = Column(Integer)
    home_shots = Column(Integer)
    away_shots = Column(Integer)
    home_shots_on_target = Column(Integer)
    away_shots_on_target = Column(Integer)
    home_corners = Column(Integer)
    away_corners = Column(Integer)
    home_fouls = Column(Integer)
    away_fouls = Column(Integer)
    home_yellow_cards = Column(Integer)
    away_yellow_cards = Column(Integer)
    home_red_cards = Column(Integer)
    away_red_cards = Column(Integer)
    
    # Expected Goals (se disponibile da API)
    home_xg = Column(Float)
    away_xg = Column(Float)
    
    # Metadata
    source = Column(String(50))  # legaseriea | football-data | api-football
    created_at = Column(DateTime, default=datetime.utcnow)

    match_rel = relationship("Match", backref="result_stats")


class ExternalDataSource(Base):
    """Traccia ultimo sync da fonti esterne."""
    __tablename__ = "external_data_sources"

    id = Column(Integer, primary_key=True)
    source_name = Column(String(50), unique=True, nullable=False)  # football-data, api-football
    last_sync = Column(DateTime)
    status = Column(String(20), default="active")  # active | error | disabled
    error_message = Column(Text)
    requests_made = Column(Integer, default=0)
    rate_limit_reset = Column(DateTime)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
