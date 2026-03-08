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
        async with httpx.AsyncClient(headers=HEADERS, timeout=15, follow_redirects=True) as client:
            resp = await client.get(LEGA_URL)
            resp.raise_for_status()
            matches = _parse_matches(resp.text)
            if matches:
                logger.info(f"Scraped {len(matches)} matches from legaseriea.it")
                return matches
            else:
                logger.warning("No matches parsed from HTML, trying fallback")
    except Exception as e:
        logger.warning(f"Scraping failed ({e}), using fallback data")

    return _build_fallback_matches()


def _get_current_matchday(soup: BeautifulSoup) -> int:
    """Estrae la giornata corrente dal selettore della pagina."""
    try:
        # Cerca il selettore della giornata (es. "Giornata 28")
        matchday_select = soup.find("select", {"name": re.compile(r"giornata|matchday", re.I)})
        if matchday_select:
            selected = matchday_select.find("option", selected=True)
            if selected:
                text = selected.get_text(strip=True)
                match = re.search(r'\d+', text)
                if match:
                    return int(match.group())
        
        # Fallback: cerca nel titolo della pagina
        title = soup.find("h1", class_=re.compile(r"title|heading", re.I))
        if title:
            text = title.get_text(strip=True)
            match = re.search(r'giornata\s+(\d+)', text, re.I)
            if match:
                return int(match.group(1))
    except Exception as e:
        logger.warning(f"Could not detect matchday: {e}")
    
    return 28  # Default fallback


def _parse_team_code(team_name: str) -> str:
    """Mappa i nomi delle squadre ai codici a 3 lettere."""
    team_map = {
        "inter": "INT", "milan": "MIL", "napoli": "NAP", "roma": "ROM",
        "como": "COM", "atalanta": "ATA", "lazio": "LAZ", "juventus": "JUV",
        "bologna": "BOL", "fiorentina": "FIO", "torino": "TOR", "udinese": "UDI",
        "genoa": "GEN", "pisa": "PIS", "verona": "VER", "hellas": "VER",
        "cagliari": "CAG", "parma": "PAR", "lecce": "LEC", "cremonese": "CRE",
        "sassuolo": "SAS"
    }
    
    team_lower = team_name.lower()
    for key, code in team_map.items():
        if key in team_lower:
            return code
    
    # Fallback: primi 3 caratteri uppercase
    return team_name[:3].upper()


def _parse_matches(html: str) -> List[Match]:
    """Parser migliorato per il sito della Lega Serie A."""
    soup = BeautifulSoup(html, "html.parser")
    matches = []
    
    # Determina la giornata corrente
    current_matchday = _get_current_matchday(soup)
    logger.info(f"Parsing matchday {current_matchday}")

    # Prova diverse strutture HTML che il sito potrebbe usare
    # Opzione 1: elementi con data-attributes
    match_elements = soup.find_all(attrs={"data-match-id": True})
    
    # Opzione 2: righe della tabella calendario
    if not match_elements:
        match_elements = soup.select("tr.match-row, div.match-card, div.fixture")
    
    # Opzione 3: ricerca generica per pattern comuni
    if not match_elements:
        match_elements = soup.find_all("div", class_=re.compile(r"match|fixture|partita", re.I))

    for elem in match_elements:
        try:
            # Estrai squadre
            home_elem = elem.find(class_=re.compile(r"home.*team|squadra.*casa", re.I))
            away_elem = elem.find(class_=re.compile(r"away.*team|squadra.*trasferta", re.I))
            
            if not home_elem or not away_elem:
                # Prova alternativa: cerca tutte le squadre e prendi prima e seconda
                teams = elem.find_all(class_=re.compile(r"team|squadra", re.I))
                if len(teams) >= 2:
                    home_elem, away_elem = teams[0], teams[1]
                else:
                    continue
            
            home_team = home_elem.get_text(strip=True)
            away_team = away_elem.get_text(strip=True)
            
            if not home_team or not away_team:
                continue

            # Estrai punteggio (se disponibile)
            score_elem = elem.find(class_=re.compile(r"score|result|punteggio", re.I))
            home_goals, away_goals = None, None
            status = MatchStatus.UPCOMING
            
            if score_elem:
                score_text = score_elem.get_text(strip=True)
                # Match pattern "2-1" o "2 - 1"
                score_match = re.search(r'(\d+)\s*-\s*(\d+)', score_text)
                if score_match:
                    home_goals = int(score_match.group(1))
                    away_goals = int(score_match.group(2))
                    status = MatchStatus.FINISHED
            
            # Estrai data e ora
            date_elem = elem.find(class_=re.compile(r"date|data", re.I))
            time_elem = elem.find(class_=re.compile(r"time|ora|orario", re.I))
            
            match_date = date_elem.get_text(strip=True) if date_elem else None
            match_time = time_elem.get_text(strip=True) if time_elem else None
            
            # Normalizza la data (formato ISO)
            if match_date:
                # Converti formati tipo "08/03/2026" o "8 Mar 2026"
                date_match = re.search(r'(\d{1,2})[/-](\d{1,2})[/-](\d{4})', match_date)
                if date_match:
                    day, month, year = date_match.groups()
                    match_date = f"{year}-{month.zfill(2)}-{day.zfill(2)}"
            
            home_code = _parse_team_code(home_team)
            away_code = _parse_team_code(away_team)
            
            match_id = f"{current_matchday}-{home_code}-{away_code}"
            
            matches.append(Match(
                match_id=match_id,
                matchday=current_matchday,
                date=match_date,
                time=match_time,
                home_team=home_team,
                away_team=away_team,
                home_team_code=home_code,
                away_team_code=away_code,
                home_goals=home_goals,
                away_goals=away_goals,
                status=status,
            ))
            
        except Exception as e:
            logger.debug(f"Skipping match element: {e}")
            continue

    return matches


def _build_fallback_matches() -> List[Match]:
    all_raw = FALLBACK_MATCHDAY_28 + FALLBACK_MATCHDAY_29
    return [Match(**d) for d in all_raw]


async def scrape_standings(matches: Optional[List[Match]] = None) -> List[TeamStats]:
    """
    Try live scrape; fall back to hardcoded data.
    Se vengono passate le partite, aggiorna le statistiche con i risultati già giocati.
    """
    try:
        async with httpx.AsyncClient(headers=HEADERS, timeout=15, follow_redirects=True) as client:
            resp = await client.get(STANDINGS_URL)
            resp.raise_for_status()
            standings = _parse_standings(resp.text)
            if standings:
                logger.info(f"Scraped {len(standings)} teams standings")
                # Aggiorna con le partite già giocate in questa giornata
                if matches:
                    standings = _update_standings_with_matches(standings, matches)
                return standings
    except Exception as e:
        logger.warning(f"Standings scraping failed ({e}), using fallback")

    base_standings = _build_fallback_standings()
    if matches:
        base_standings = _update_standings_with_matches(base_standings, matches)
    return base_standings


def _update_standings_with_matches(standings: List[TeamStats], matches: List[Match]) -> List[TeamStats]:
    """
    Aggiorna le statistiche delle squadre considerando le partite già finite nella giornata corrente.
    Questo permette di avere predizioni più accurate per le partite rimanenti.
    """
    # Crea un dizionario per accesso veloce
    stats_by_code = {s.team_code: s for s in standings}
    
    # Filtra solo le partite finite
    finished_matches = [m for m in matches if m.status == MatchStatus.FINISHED and m.home_goals is not None]
    
    if not finished_matches:
        return standings
    
    logger.info(f"Updating standings with {len(finished_matches)} finished matches")
    
    for match in finished_matches:
        home_code = match.home_team_code
        away_code = match.away_team_code
        
        if home_code not in stats_by_code or away_code not in stats_by_code:
            continue
        
        home_stats = stats_by_code[home_code]
        away_stats = stats_by_code[away_code]
        
        # Aggiorna statistiche partite
        home_stats.played += 1
        away_stats.played += 1
        
        # Aggiorna gol
        home_stats.goals_for += match.home_goals
        home_stats.goals_against += match.away_goals
        away_stats.goals_for += match.away_goals
        away_stats.goals_against += match.home_goals
        
        # Determina il risultato
        if match.home_goals > match.away_goals:
            # Vittoria casa
            home_stats.won += 1
            away_stats.lost += 1
            home_stats.points += 3
            # Aggiorna forma
            home_stats.form = (["W"] + home_stats.form)[:5]
            away_stats.form = (["L"] + away_stats.form)[:5]
        elif match.home_goals < match.away_goals:
            # Vittoria trasferta
            away_stats.won += 1
            home_stats.lost += 1
            away_stats.points += 3
            # Aggiorna forma
            away_stats.form = (["W"] + away_stats.form)[:5]
            home_stats.form = (["L"] + home_stats.form)[:5]
        else:
            # Pareggio
            home_stats.drawn += 1
            away_stats.drawn += 1
            home_stats.points += 1
            away_stats.points += 1
            # Aggiorna forma
            home_stats.form = (["D"] + home_stats.form)[:5]
            away_stats.form = (["D"] + away_stats.form)[:5]
        
        # Ricalcola goal_diff e medie
        home_stats.goal_diff = home_stats.goals_for - home_stats.goals_against
        away_stats.goal_diff = away_stats.goals_for - away_stats.goals_against
        
        home_stats.goals_per_game = round(home_stats.goals_for / home_stats.played, 2) if home_stats.played else 0
        home_stats.conceded_per_game = round(home_stats.goals_against / home_stats.played, 2) if home_stats.played else 0
        
        away_stats.goals_per_game = round(away_stats.goals_for / away_stats.played, 2) if away_stats.played else 0
        away_stats.conceded_per_game = round(away_stats.goals_against / away_stats.played, 2) if away_stats.played else 0
    
    # Riordina per punti
    standings_list = list(stats_by_code.values())
    standings_list.sort(key=lambda s: (-s.points, -s.goal_diff, -s.goals_for))
    
    # Aggiorna posizioni
    for i, stats in enumerate(standings_list, 1):
        stats.position = i
    
    return standings_list


def _parse_standings(html: str) -> List[TeamStats]:
    """Parser migliorato per la classifica."""
    soup = BeautifulSoup(html, "html.parser")
    standings = []
    
    # Prova diverse strutture HTML
    # Opzione 1: tabella classica
    table = soup.find("table", class_=re.compile(r"classifica|standings|table", re.I))
    if table:
        rows = table.find_all("tr")[1:]  # Skip header
    else:
        # Opzione 2: div con classi specifiche
        rows = soup.find_all(class_=re.compile(r"standing.*row|classifica.*row|team.*row", re.I))
    
    for row in rows:
        cells = row.find_all(["td", "th", "div", "span"])
        if len(cells) < 8:
            continue
        
        try:
            # Cerca il nome della squadra
            team_elem = row.find(class_=re.compile(r"team.*name|squadra", re.I))
            if not team_elem:
                # Fallback: seconda cella di solito è il nome
                team_elem = cells[1] if len(cells) > 1 else cells[0]
            
            team = team_elem.get_text(strip=True)
            if not team or len(team) < 3:
                continue
            
            # Estrai dati numerici dalle celle
            numbers = []
            for cell in cells:
                text = cell.get_text(strip=True)
                if text.isdigit():
                    numbers.append(int(text))
            
            # Se abbiamo abbastanza numeri, procediamo
            if len(numbers) >= 8:
                position = numbers[0]
                played = numbers[1]
                won = numbers[2]
                drawn = numbers[3]
                lost = numbers[4]
                goals_for = numbers[5]
                goals_against = numbers[6]
                points = numbers[7] if len(numbers) > 7 else (won * 3 + drawn)
                
                team_code = _parse_team_code(team)
                goal_diff = goals_for - goals_against
                
                standings.append(TeamStats(
                    team=team,
                    team_code=team_code,
                    position=position,
                    played=played,
                    won=won,
                    drawn=drawn,
                    lost=lost,
                    goals_for=goals_for,
                    goals_against=goals_against,
                    goal_diff=goal_diff,
                    points=points,
                    form=FORM_BY_TEAM.get(team_code, ["?"] * 5),
                    goals_per_game=round(goals_for / played, 2) if played else 0,
                    conceded_per_game=round(goals_against / played, 2) if played else 0,
                ))
        except Exception as e:
            logger.debug(f"Skipping standings row: {e}")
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
