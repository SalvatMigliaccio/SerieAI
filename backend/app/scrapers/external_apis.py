"""
Client per API esterne:
- Football-Data.org (free tier)
- API-Football (RapidAPI)
- Altri servizi per infortuni, statistiche giocatori, etc.
"""
import os
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import httpx

logger = logging.getLogger(__name__)

# API Keys (da .env)
FOOTBALL_DATA_API_KEY = os.getenv("FOOTBALL_DATA_API_KEY", "")
API_FOOTBALL_KEY = os.getenv("API_FOOTBALL_KEY", "")

# Endpoints
FOOTBALL_DATA_BASE = "https://api.football-data.org/v4"
API_FOOTBALL_BASE = "https://v3.football.api-sports.io"

# Serie A ID su diverse piattaforme
SERIE_A_FOOTBALL_DATA_ID = 2019  # Serie A italiana
SERIE_A_API_FOOTBALL_ID = 135     # Serie A italiana

# Cache per rate limiting
_last_request = {}
_rate_limit_wait = {
    "football-data": 60,  # 10 requests per minute = 6s tra richieste
    "api-football": 3,    # Free tier: molto limitato
}


async def _rate_limited_get(source: str, url: str, headers: Dict) -> Optional[Dict]:
    """Gestisce rate limiting per le API."""
    global _last_request
    
    # Controlla ultima richiesta
    if source in _last_request:
        elapsed = (datetime.utcnow() - _last_request[source]).total_seconds()
        wait_time = _rate_limit_wait.get(source, 1)
        if elapsed < wait_time:
            logger.warning(f"Rate limit: waiting {wait_time - elapsed:.1f}s for {source}")
            import asyncio
            await asyncio.sleep(wait_time - elapsed)
    
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(url, headers=headers)
            _last_request[source] = datetime.utcnow()
            
            if resp.status_code == 429:
                logger.error(f"Rate limit exceeded for {source}")
                return None
            
            resp.raise_for_status()
            return resp.json()
    except Exception as e:
        logger.error(f"API request failed for {source}: {e}")
        return None


# ══════════════════════════════════════════════════════════════════════════════
# FOOTBALL-DATA.ORG
# ══════════════════════════════════════════════════════════════════════════════

async def get_matches_from_football_data() -> Optional[List[Dict]]:
    """
    Ottiene partite Serie A da football-data.org.
    Include: fixture, risultati, statistiche base.
    """
    if not FOOTBALL_DATA_API_KEY:
        logger.warning("FOOTBALL_DATA_API_KEY not set")
        return None
    
    url = f"{FOOTBALL_DATA_BASE}/competitions/{SERIE_A_FOOTBALL_DATA_ID}/matches?status=SCHEDULED,LIVE,FINISHED"
    headers = {"X-Auth-Token": FOOTBALL_DATA_API_KEY}
    
    data = await _rate_limited_get("football-data", url, headers)
    if not data or "matches" not in data:
        return None
    
    logger.info(f"Retrieved {len(data['matches'])} matches from football-data.org")
    return data["matches"]


async def get_standings_from_football_data() -> Optional[List[Dict]]:
    """Ottiene classifica Serie A."""
    if not FOOTBALL_DATA_API_KEY:
        return None
    
    url = f"{FOOTBALL_DATA_BASE}/competitions/{SERIE_A_FOOTBALL_DATA_ID}/standings"
    headers = {"X-Auth-Token": FOOTBALL_DATA_API_KEY}
    
    data = await _rate_limited_get("football-data", url, headers)
    if not data or "standings" not in data:
        return None
    
    # Estrai la classifica totale (non solo casa/trasferta)
    for standing_type in data["standings"]:
        if standing_type["type"] == "TOTAL":
            logger.info(f"Retrieved standings from football-data.org")
            return standing_type["table"]
    
    return None


async def get_team_from_football_data(team_id: int) -> Optional[Dict]:
    """Ottiene dettagli squadra e rosa giocatori."""
    if not FOOTBALL_DATA_API_KEY:
        return None
    
    url = f"{FOOTBALL_DATA_BASE}/teams/{team_id}"
    headers = {"X-Auth-Token": FOOTBALL_DATA_API_KEY}
    
    data = await _rate_limited_get("football-data", url, headers)
    return data


# ══════════════════════════════════════════════════════════════════════════════
# API-FOOTBALL (RapidAPI)
# ══════════════════════════════════════════════════════════════════════════════

async def get_injuries_from_api_football() -> Optional[List[Dict]]:
    """
    Ottiene infortuni e squalifiche Serie A.
    API-Football ha endpoint dedicato per injuries.
    """
    if not API_FOOTBALL_KEY:
        logger.warning("API_FOOTBALL_KEY not set")
        return None
    
    # Season corrente
    season = 2025  # Aggiorna in base all'anno
    
    url = f"{API_FOOTBALL_BASE}/injuries"
    headers = {
        "x-rapidapi-key": API_FOOTBALL_KEY,
        "x-rapidapi-host": "v3.football.api-sports.io"
    }
    params = {
        "league": SERIE_A_API_FOOTBALL_ID,
        "season": season
    }
    
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(url, headers=headers, params=params)
            _last_request["api-football"] = datetime.utcnow()
            
            if resp.status_code == 429:
                logger.error("API-Football rate limit exceeded")
                return None
            
            resp.raise_for_status()
            data = resp.json()
            
            if data.get("response"):
                logger.info(f"Retrieved {len(data['response'])} injuries from API-Football")
                return data["response"]
    except Exception as e:
        logger.error(f"API-Football injuries request failed: {e}")
    
    return None


async def get_players_stats_from_api_football(team_id: int) -> Optional[List[Dict]]:
    """Ottiene statistiche giocatori di una squadra."""
    if not API_FOOTBALL_KEY:
        return None
    
    season = 2025
    url = f"{API_FOOTBALL_BASE}/players"
    headers = {
        "x-rapidapi-key": API_FOOTBALL_KEY,
        "x-rapidapi-host": "v3.football.api-sports.io"
    }
    params = {
        "team": team_id,
        "season": season,
        "league": SERIE_A_API_FOOTBALL_ID
    }
    
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(url, headers=headers, params=params)
            _last_request["api-football"] = datetime.utcnow()
            
            resp.raise_for_status()
            data = resp.json()
            
            if data.get("response"):
                return data["response"]
    except Exception as e:
        logger.error(f"API-Football players request failed: {e}")
    
    return None


async def get_match_statistics_from_api_football(fixture_id: int) -> Optional[Dict]:
    """
    Ottiene statistiche dettagliate di una partita (possesso, tiri, ecc).
    Utile per salvare risultati dettagliati.
    """
    if not API_FOOTBALL_KEY:
        return None
    
    url = f"{API_FOOTBALL_BASE}/fixtures/statistics"
    headers = {
        "x-rapidapi-key": API_FOOTBALL_KEY,
        "x-rapidapi-host": "v3.football.api-sports.io"
    }
    params = {"fixture": fixture_id}
    
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(url, headers=headers, params=params)
            _last_request["api-football"] = datetime.utcnow()
            
            resp.raise_for_status()
            data = resp.json()
            
            if data.get("response"):
                return data["response"]
    except Exception as e:
        logger.error(f"API-Football match stats request failed: {e}")
    
    return None


# ══════════════════════════════════════════════════════════════════════════════
# SOFASCORE (Scraping alternativo per forme e rating)
# ══════════════════════════════════════════════════════════════════════════════

async def get_player_ratings_from_sofascore(player_name: str) -> Optional[Dict]:
    """
    Sofascore ha rating dettagliati dei giocatori.
    Richiede scraping HTML o uso di API non ufficiale.
    """
    # TODO: Implementare parser per Sofascore se necessario
    # Per ora placeholder
    logger.info(f"Sofascore scraping not implemented yet for {player_name}")
    return None


# ══════════════════════════════════════════════════════════════════════════════
# HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def parse_football_data_match(match_data: Dict) -> Dict:
    """Converte match da football-data.org al nostro formato."""
    home_team = match_data["homeTeam"]["name"]
    away_team = match_data["awayTeam"]["name"]
    
    status_map = {
        "SCHEDULED": "upcoming",
        "TIMED": "upcoming",
        "IN_PLAY": "live",
        "PAUSED": "live",
        "FINISHED": "finished",
        "POSTPONED": "postponed",
        "CANCELLED": "cancelled"
    }
    
    score = match_data.get("score", {})
    full_time = score.get("fullTime", {})
    
    return {
        "external_id": str(match_data["id"]),
        "home_team": home_team,
        "away_team": away_team,
        "home_team_code": home_team[:3].upper(),
        "away_team_code": away_team[:3].upper(),
        "home_goals": full_time.get("home"),
        "away_goals": full_time.get("away"),
        "status": status_map.get(match_data["status"], "upcoming"),
        "date": match_data.get("utcDate", "")[:10] if match_data.get("utcDate") else None,
        "matchday": match_data.get("matchday", 1),
        "venue": match_data.get("venue"),
    }


def parse_football_data_standing(team_data: Dict) -> Dict:
    """Converte classifica da football-data.org al nostro formato."""
    team = team_data["team"]
    
    return {
        "team": team["name"],
        "team_code": team["shortName"] or team["name"][:3].upper(),
        "position": team_data["position"],
        "played": team_data["playedGames"],
        "won": team_data["won"],
        "drawn": team_data["draw"],
        "lost": team_data["lost"],
        "goals_for": team_data["goalsFor"],
        "goals_against": team_data["goalsAgainst"],
        "goal_diff": team_data["goalDifference"],
        "points": team_data["points"],
    }


def parse_api_football_injury(injury_data: Dict) -> Dict:
    """Converte injury da API-Football al nostro formato."""
    player = injury_data.get("player", {})
    team = injury_data.get("team", {})
    fixture = injury_data.get("fixture", {})
    
    return {
        "player_name": player.get("name"),
        "player_external_id": str(player.get("id")),
        "team_name": team.get("name"),
        "injury_type": injury_data.get("player", {}).get("reason", "Unknown"),
        "status": "active" if not fixture.get("date") else "recovered",
    }


# ══════════════════════════════════════════════════════════════════════════════
# MAIN SYNC FUNCTION
# ══════════════════════════════════════════════════════════════════════════════

async def sync_all_external_data() -> Dict[str, int]:
    """
    Esegue sync completo da tutte le sorgenti esterne.
    Ritorna contatori di quanti dati sono stati recuperati.
    """
    stats = {
        "matches": 0,
        "standings": 0,
        "injuries": 0,
        "players": 0,
        "errors": 0
    }
    
    # 1. Matches da football-data.org
    try:
        matches = await get_matches_from_football_data()
        if matches:
            stats["matches"] = len(matches)
    except Exception as e:
        logger.error(f"Error syncing matches: {e}")
        stats["errors"] += 1
    
    # 2. Standings da football-data.org
    try:
        standings = await get_standings_from_football_data()
        if standings:
            stats["standings"] = len(standings)
    except Exception as e:
        logger.error(f"Error syncing standings: {e}")
        stats["errors"] += 1
    
    # 3. Injuries da API-Football
    try:
        injuries = await get_injuries_from_api_football()
        if injuries:
            stats["injuries"] = len(injuries)
    except Exception as e:
        logger.error(f"Error syncing injuries: {e}")
        stats["errors"] += 1
    
    logger.info(f"External data sync complete: {stats}")
    return stats
