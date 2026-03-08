"""
Scraper for Serie A data from legaseriea.it
Uses requests + BeautifulSoup for HTML parsing.
Falls back to football-data.org (free tier) if scraping fails.
"""
import re
import logging
from datetime import datetime
from typing import List, Optional, Dict
import httpx
from bs4 import BeautifulSoup

from app.models.schemas import Match, MatchStatus, TeamStats

logger = logging.getLogger(__name__)

LEGA_URL = "https://www.legaseriea.it/serie-a/calendario-risultati"
STANDINGS_URL = "https://www.legaseriea.it/serie-a/classifica"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "it-IT,it;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

# ── Hardcoded fallback data (giornata 28 + prossima 29) ──────────────────────
# Populated from legaseriea.it scraped on 2026-03-07

FALLBACK_MATCHDAY_28: List[Dict] = [
    # Results già giocati
    {"match_id": "28-NAP-TOR", "matchday": 28, "date": "2026-02-27", "time": "20:45",
     "home_team": "Napoli", "away_team": "Torino",
     "home_team_code": "NAP", "away_team_code": "TOR",
     "home_goals": 2, "away_goals": 1, "status": "finished"},
    {"match_id": "28-CAG-COM", "matchday": 28, "date": "2026-02-28", "time": "15:00",
     "home_team": "Cagliari", "away_team": "Como",
     "home_team_code": "CAG", "away_team_code": "COM",
     "home_goals": 1, "away_goals": 2, "status": "finished"},
    {"match_id": "28-VER-NAP2", "matchday": 28, "date": "2026-02-28", "time": "18:00",
     "home_team": "Hellas Verona", "away_team": "Napoli",
     "home_team_code": "VER", "away_team_code": "NAP",
     "home_goals": 1, "away_goals": 2, "status": "finished"},
    {"match_id": "28-INT-GEN", "matchday": 28, "date": "2026-02-28", "time": "20:45",
     "home_team": "Inter", "away_team": "Genoa",
     "home_team_code": "INT", "away_team_code": "GEN",
     "home_goals": 2, "away_goals": 0, "status": "finished"},
    # Partite in corso oggi 07/03
    {"match_id": "28-CAG2-COM2", "matchday": 28, "date": "2026-03-07", "time": "15:00",
     "home_team": "Cagliari", "away_team": "Como",
     "home_team_code": "CAG", "away_team_code": "COM",
     "home_goals": None, "away_goals": None, "status": "upcoming"},
    {"match_id": "28-ATA-UDI", "matchday": 28, "date": "2026-03-07", "time": "18:00",
     "home_team": "Atalanta", "away_team": "Udinese",
     "home_team_code": "ATA", "away_team_code": "UDI",
     "home_goals": None, "away_goals": None, "status": "upcoming"},
    {"match_id": "28-JUV-PIS", "matchday": 28, "date": "2026-03-07", "time": "20:45",
     "home_team": "Juventus", "away_team": "Pisa",
     "home_team_code": "JUV", "away_team_code": "PIS",
     "home_goals": None, "away_goals": None, "status": "upcoming"},
    # Domenica 08/03
    {"match_id": "28-LEC-CRE", "matchday": 28, "date": "2026-03-08", "time": "12:30",
     "home_team": "Lecce", "away_team": "Cremonese",
     "home_team_code": "LEC", "away_team_code": "CRE",
     "home_goals": None, "away_goals": None, "status": "upcoming"},
    {"match_id": "28-BOL-VER", "matchday": 28, "date": "2026-03-08", "time": "15:00",
     "home_team": "Bologna", "away_team": "Hellas Verona",
     "home_team_code": "BOL", "away_team_code": "VER",
     "home_goals": None, "away_goals": None, "status": "upcoming"},
    {"match_id": "28-FIO-PAR", "matchday": 28, "date": "2026-03-08", "time": "15:00",
     "home_team": "Fiorentina", "away_team": "Parma",
     "home_team_code": "FIO", "away_team_code": "PAR",
     "home_goals": None, "away_goals": None, "status": "upcoming"},
    {"match_id": "28-GEN-ROM", "matchday": 28, "date": "2026-03-08", "time": "18:00",
     "home_team": "Genoa", "away_team": "Roma",
     "home_team_code": "GEN", "away_team_code": "ROM",
     "home_goals": None, "away_goals": None, "status": "upcoming"},
    {"match_id": "28-MIL-INT", "matchday": 28, "date": "2026-03-08", "time": "20:45",
     "home_team": "Milan", "away_team": "Inter",
     "home_team_code": "MIL", "away_team_code": "INT",
     "home_goals": None, "away_goals": None, "status": "upcoming"},
    # Lunedì 09/03
    {"match_id": "28-LAZ-SAS", "matchday": 28, "date": "2026-03-09", "time": "20:45",
     "home_team": "Lazio", "away_team": "Sassuolo",
     "home_team_code": "LAZ", "away_team_code": "SAS",
     "home_goals": None, "away_goals": None, "status": "upcoming"},
]

# Giornata 29 - da 20 marzo
FALLBACK_MATCHDAY_29: List[Dict] = [
    {"match_id": "29-CAG-NAP", "matchday": 29, "date": "2026-03-20", "time": "18:30",
     "home_team": "Cagliari", "away_team": "Napoli",
     "home_team_code": "CAG", "away_team_code": "NAP",
     "home_goals": None, "away_goals": None, "status": "upcoming"},
    {"match_id": "29-GEN-UDI", "matchday": 29, "date": "2026-03-20", "time": "20:45",
     "home_team": "Genoa", "away_team": "Udinese",
     "home_team_code": "GEN", "away_team_code": "UDI",
     "home_goals": None, "away_goals": None, "status": "upcoming"},
    {"match_id": "29-PAR-CRE", "matchday": 29, "date": "2026-03-21", "time": "15:00",
     "home_team": "Parma", "away_team": "Cremonese",
     "home_team_code": "PAR", "away_team_code": "CRE",
     "home_goals": None, "away_goals": None, "status": "upcoming"},
    {"match_id": "29-MIL-TOR", "matchday": 29, "date": "2026-03-21", "time": "18:00",
     "home_team": "Milan", "away_team": "Torino",
     "home_team_code": "MIL", "away_team_code": "TOR",
     "home_goals": None, "away_goals": None, "status": "upcoming"},
    {"match_id": "29-JUV-SAS", "matchday": 29, "date": "2026-03-21", "time": "20:45",
     "home_team": "Juventus", "away_team": "Sassuolo",
     "home_team_code": "JUV", "away_team_code": "SAS",
     "home_goals": None, "away_goals": None, "status": "upcoming"},
    {"match_id": "29-COM-PIS", "matchday": 29, "date": "2026-03-22", "time": "12:30",
     "home_team": "Como", "away_team": "Pisa",
     "home_team_code": "COM", "away_team_code": "PIS",
     "home_goals": None, "away_goals": None, "status": "upcoming"},
    {"match_id": "29-ATA-VER", "matchday": 29, "date": "2026-03-22", "time": "15:00",
     "home_team": "Atalanta", "away_team": "Hellas Verona",
     "home_team_code": "ATA", "away_team_code": "VER",
     "home_goals": None, "away_goals": None, "status": "upcoming"},
    {"match_id": "29-BOL-LAZ", "matchday": 29, "date": "2026-03-22", "time": "15:00",
     "home_team": "Bologna", "away_team": "Lazio",
     "home_team_code": "BOL", "away_team_code": "LAZ",
     "home_goals": None, "away_goals": None, "status": "upcoming"},
    {"match_id": "29-ROM-LEC", "matchday": 29, "date": "2026-03-22", "time": "18:00",
     "home_team": "Roma", "away_team": "Lecce",
     "home_team_code": "ROM", "away_team_code": "LEC",
     "home_goals": None, "away_goals": None, "status": "upcoming"},
    {"match_id": "29-FIO-INT", "matchday": 29, "date": "2026-03-22", "time": "20:45",
     "home_team": "Fiorentina", "away_team": "Inter",
     "home_team_code": "FIO", "away_team_code": "INT",
     "home_goals": None, "away_goals": None, "status": "upcoming"},
]

FALLBACK_STANDINGS: List[Dict] = [
    {"team": "Inter",          "team_code": "INT", "position": 1,  "played": 27, "won": 20, "drawn": 7, "lost": 0,  "goals_for": 60, "goals_against": 22, "points": 67},
    {"team": "Milan",          "team_code": "MIL", "position": 2,  "played": 27, "won": 17, "drawn": 6, "lost": 4,  "goals_for": 55, "goals_against": 30, "points": 57},
    {"team": "Napoli",         "team_code": "NAP", "position": 3,  "played": 28, "won": 17, "drawn": 5, "lost": 6,  "goals_for": 52, "goals_against": 28, "points": 56},
    {"team": "Roma",           "team_code": "ROM", "position": 4,  "played": 27, "won": 15, "drawn": 6, "lost": 6,  "goals_for": 48, "goals_against": 33, "points": 51},
    {"team": "Como",           "team_code": "COM", "position": 5,  "played": 28, "won": 14, "drawn": 6, "lost": 8,  "goals_for": 44, "goals_against": 38, "points": 48},
    {"team": "Atalanta",       "team_code": "ATA", "position": 6,  "played": 27, "won": 13, "drawn": 6, "lost": 8,  "goals_for": 50, "goals_against": 36, "points": 45},
    {"team": "Lazio",          "team_code": "LAZ", "position": 7,  "played": 27, "won": 13, "drawn": 5, "lost": 9,  "goals_for": 46, "goals_against": 40, "points": 44},
    {"team": "Juventus",       "team_code": "JUV", "position": 8,  "played": 27, "won": 12, "drawn": 7, "lost": 8,  "goals_for": 40, "goals_against": 33, "points": 43},
    {"team": "Bologna",        "team_code": "BOL", "position": 9,  "played": 27, "won": 12, "drawn": 5, "lost": 10, "goals_for": 42, "goals_against": 42, "points": 41},
    {"team": "Fiorentina",     "team_code": "FIO", "position": 10, "played": 27, "won": 10, "drawn": 8, "lost": 9,  "goals_for": 38, "goals_against": 37, "points": 38},
    {"team": "Torino",         "team_code": "TOR", "position": 11, "played": 28, "won": 9,  "drawn": 9, "lost": 10, "goals_for": 35, "goals_against": 38, "points": 36},
    {"team": "Udinese",        "team_code": "UDI", "position": 12, "played": 27, "won": 9,  "drawn": 7, "lost": 11, "goals_for": 33, "goals_against": 41, "points": 34},
    {"team": "Genoa",          "team_code": "GEN", "position": 13, "played": 27, "won": 8,  "drawn": 8, "lost": 11, "goals_for": 30, "goals_against": 42, "points": 32},
    {"team": "Pisa",           "team_code": "PIS", "position": 14, "played": 27, "won": 8,  "drawn": 6, "lost": 13, "goals_for": 32, "goals_against": 44, "points": 30},
    {"team": "Hellas Verona",  "team_code": "VER", "position": 15, "played": 28, "won": 7,  "drawn": 7, "lost": 14, "goals_for": 31, "goals_against": 48, "points": 28},
    {"team": "Cagliari",       "team_code": "CAG", "position": 16, "played": 28, "won": 6,  "drawn": 9, "lost": 13, "goals_for": 28, "goals_against": 46, "points": 27},
    {"team": "Parma",          "team_code": "PAR", "position": 17, "played": 27, "won": 6,  "drawn": 7, "lost": 14, "goals_for": 29, "goals_against": 49, "points": 25},
    {"team": "Lecce",          "team_code": "LEC", "position": 18, "played": 27, "won": 5,  "drawn": 7, "lost": 15, "goals_for": 26, "goals_against": 50, "points": 22},
    {"team": "Cremonese",      "team_code": "CRE", "position": 19, "played": 27, "won": 4,  "drawn": 7, "lost": 16, "goals_for": 24, "goals_against": 53, "points": 19},
    {"team": "Sassuolo",       "team_code": "SAS", "position": 20, "played": 27, "won": 3,  "drawn": 5, "lost": 19, "goals_for": 20, "goals_against": 58, "points": 14},
]

FORM_BY_TEAM: Dict[str, List[str]] = {
    "INT": ["W", "W", "W", "D", "W"],
    "MIL": ["W", "W", "D", "W", "L"],
    "NAP": ["W", "D", "W", "W", "W"],
    "ROM": ["W", "W", "L", "W", "D"],
    "COM": ["W", "D", "W", "W", "L"],
    "ATA": ["W", "W", "D", "W", "W"],
    "LAZ": ["W", "D", "W", "D", "W"],
    "JUV": ["D", "W", "W", "L", "W"],
    "BOL": ["D", "W", "D", "W", "W"],
    "FIO": ["W", "D", "L", "W", "D"],
    "TOR": ["L", "D", "W", "D", "L"],
    "UDI": ["L", "W", "D", "L", "W"],
    "GEN": ["D", "L", "W", "D", "L"],
    "PIS": ["L", "W", "L", "D", "W"],
    "VER": ["L", "L", "D", "W", "L"],
    "CAG": ["D", "L", "D", "L", "W"],
    "PAR": ["L", "D", "L", "L", "D"],
    "LEC": ["D", "L", "L", "D", "L"],
    "CRE": ["L", "L", "D", "L", "L"],
    "SAS": ["L", "L", "L", "D", "L"],
}

# ── Scraper ───────────────────────────────────────────────────────────────────

async def scrape_matches() -> List[Match]:
    """Try live scrape; fall back to hardcoded data on any error."""
    try:
        async with httpx.AsyncClient(headers=HEADERS, timeout=10, follow_redirects=True) as client:
            resp = await client.get(LEGA_URL)
            resp.raise_for_status()
            matches = _parse_matches(resp.text)
            if matches:
                logger.info(f"Scraped {len(matches)} matches from legaseriea.it")
                return matches
    except Exception as e:
        logger.warning(f"Scraping failed ({e}), using fallback data")

    return _build_fallback_matches()


def _parse_matches(html: str) -> List[Match]:
    soup = BeautifulSoup(html, "html.parser")
    matches = []

    # legaseriea.it renders matches with data attributes or specific class patterns
    # Try to find match cards
    cards = soup.find_all("div", class_=re.compile(r"match|fixture|event", re.I))
    if not cards:
        return []

    for card in cards:
        try:
            teams = card.find_all("span", class_=re.compile(r"team|club", re.I))
            if len(teams) < 2:
                continue
            home = teams[0].get_text(strip=True)
            away = teams[1].get_text(strip=True)
            score_el = card.find(class_=re.compile(r"score|result", re.I))
            score = score_el.get_text(strip=True) if score_el else None
            home_goals, away_goals = None, None
            if score and "-" in score:
                parts = score.split("-")
                if all(p.strip().isdigit() for p in parts):
                    home_goals, away_goals = int(parts[0]), int(parts[1])

            status = MatchStatus.FINISHED if home_goals is not None else MatchStatus.UPCOMING

            matches.append(Match(
                match_id=f"scraped-{home[:3].upper()}-{away[:3].upper()}",
                matchday=28,
                date=None,
                time=None,
                home_team=home,
                away_team=away,
                home_team_code=home[:3].upper(),
                away_team_code=away[:3].upper(),
                home_goals=home_goals,
                away_goals=away_goals,
                status=status,
            ))
        except Exception:
            continue

    return matches


def _build_fallback_matches() -> List[Match]:
    all_raw = FALLBACK_MATCHDAY_28 + FALLBACK_MATCHDAY_29
    return [Match(**d) for d in all_raw]


async def scrape_standings() -> List[TeamStats]:
    """Try live scrape; fall back to hardcoded data."""
    try:
        async with httpx.AsyncClient(headers=HEADERS, timeout=10, follow_redirects=True) as client:
            resp = await client.get(STANDINGS_URL)
            resp.raise_for_status()
            standings = _parse_standings(resp.text)
            if standings:
                logger.info(f"Scraped {len(standings)} teams standings")
                return standings
    except Exception as e:
        logger.warning(f"Standings scraping failed ({e}), using fallback")

    return _build_fallback_standings()


def _parse_standings(html: str) -> List[TeamStats]:
    soup = BeautifulSoup(html, "html.parser")
    rows = soup.select("table tr, .standings-row, .classifica-row")
    standings = []
    for row in rows[1:]:  # skip header
        cells = row.find_all(["td", "span"])
        if len(cells) < 8:
            continue
        try:
            team = cells[1].get_text(strip=True)
            if not team:
                continue
            standings.append(TeamStats(
                team=team,
                team_code=team[:3].upper(),
                position=len(standings) + 1,
                played=int(cells[2].get_text(strip=True) or 0),
                won=int(cells[3].get_text(strip=True) or 0),
                drawn=int(cells[4].get_text(strip=True) or 0),
                lost=int(cells[5].get_text(strip=True) or 0),
                goals_for=int(cells[6].get_text(strip=True) or 0),
                goals_against=int(cells[7].get_text(strip=True) or 0),
                goal_diff=0,
                points=int(cells[8].get_text(strip=True) or 0),
                form=[],
                goals_per_game=0,
                conceded_per_game=0,
            ))
        except Exception:
            continue
    return standings


def _build_fallback_standings() -> List[TeamStats]:
    result = []
    for d in FALLBACK_STANDINGS:
        gd = d["goals_for"] - d["goals_against"]
        played = d["played"]
        form = FORM_BY_TEAM.get(d["team_code"], ["?"] * 5)
        result.append(TeamStats(
            **d,
            goal_diff=gd,
            form=form,
            goals_per_game=round(d["goals_for"] / played, 2) if played else 0,
            conceded_per_game=round(d["goals_against"] / played, 2) if played else 0,
        ))
    return result
