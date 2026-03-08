"""
Servizio per gestire infortuni e squalifiche dei giocatori.
Calcola l'impatto sulla forza della squadra nelle predizioni.
"""
import logging
from datetime import datetime
from typing import List, Dict, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import and_, or_

from app.db.models import Player, Injury, Suspension, Team
from app.scrapers.external_apis import get_injuries_from_api_football

logger = logging.getLogger(__name__)

# Peso importanza giocatore per posizione
POSITION_WEIGHT = {
    "GK": 1.5,   # Portiere molto importante
    "DEF": 1.0,  # Difensore
    "MID": 1.2,  # Centrocampista (chiave del gioco)
    "FWD": 1.3,  # Attaccante (fa gol)
}


async def sync_injuries_from_api(db: AsyncSession) -> int:
    """
    Sincronizza infortuni da API esterne e salva nel DB.
    Returns: numero di infortuni aggiornati
    """
    count = 0
    
    try:
        injuries_data = await get_injuries_from_api_football()
        if not injuries_data:
            logger.warning("No injuries data from API")
            return 0
        
        for injury_info in injuries_data:
            player_name = injury_info.get("player_name")
            player_ext_id = injury_info.get("player_external_id")
            
            if not player_name or not player_ext_id:
                continue
            
            # Trova o crea player
            result = await db.execute(
                db.query(Player).filter(Player.external_id == player_ext_id)
            )
            player = result.scalar_one_or_none()
            
            if not player:
                # Player non nel DB, skip o crealo
                logger.debug(f"Player {player_name} not in DB, skipping")
                continue
            
            # Controlla se injury già esiste e è attiva
            result = await db.execute(
                db.query(Injury).filter(
                    and_(
                        Injury.player_id == player.id,
                        Injury.status == "active"
                    )
                )
            )
            existing = result.scalar_one_or_none()
            
            if not existing:
                # Crea nuova injury
                injury = Injury(
                    player_id=player.id,
                    injury_type=injury_info.get("injury_type", "Unknown"),
                    severity="moderate",  # Default, API non sempre fornisce
                    start_date=datetime.utcnow(),
                    status="active"
                )
                db.add(injury)
                count += 1
                logger.info(f"Added injury for {player_name}: {injury.injury_type}")
        
        await db.commit()
        logger.info(f"Synced {count} injuries from API")
        
    except Exception as e:
        logger.error(f"Error syncing injuries: {e}")
        await db.rollback()
    
    return count


async def get_team_unavailable_players(
    db: AsyncSession, 
    team_code: str, 
    matchday: Optional[int] = None
) -> Dict[str, List[Player]]:
    """
    Ottiene lista giocatori indisponibili per una squadra.
    
    Returns:
        {
            "injured": [Player, ...],
            "suspended": [Player, ...]
        }
    """
    # Trova team
    result = await db.execute(
        db.query(Team).filter(Team.code == team_code)
    )
    team = result.scalar_one_or_none()
    
    if not team:
        return {"injured": [], "suspended": []}
    
    # Trova giocatori infortunati
    result = await db.execute(
        db.query(Player).join(Injury).filter(
            and_(
                Player.team_id == team.id,
                Injury.status == "active",
                or_(
                    Injury.expected_return.is_(None),
                    Injury.expected_return > datetime.utcnow()
                )
            )
        )
    )
    injured = result.scalars().all()
    
    # Trova giocatori squalificati
    suspended = []
    if matchday:
        result = await db.execute(
            db.query(Player).join(Suspension).filter(
                and_(
                    Player.team_id == team.id,
                    Suspension.status == "active",
                    Suspension.start_matchday <= matchday,
                    or_(
                        Suspension.end_matchday.is_(None),
                        Suspension.end_matchday >= matchday
                    )
                )
            )
        )
        suspended = result.scalars().all()
    
    return {
        "injured": injured,
        "suspended": suspended
    }


def calculate_team_strength_impact(
    unavailable: Dict[str, List[Player]],
    team_stats: Optional[object] = None
) -> float:
    """
    Calcola l'impatto degli indisponibili sulla forza della squadra.
    
    Returns:
        Fattore moltiplicativo (0.7 - 1.0):
        - 1.0 = nessun impatto
        - 0.9 = impatto leggero
        - 0.7 = impatto grave
    """
    if not unavailable:
        return 1.0
    
    injured = unavailable.get("injured", [])
    suspended = unavailable.get("suspended", [])
    all_unavailable = injured + suspended
    
    if not all_unavailable:
        return 1.0
    
    total_impact = 0.0
    
    for player in all_unavailable:
        # Base impact dal rating del giocatore
        player_quality = player.average_rating or 6.5
        base_impact = (player_quality - 5.0) / 10.0  # Normalizza 5-10 → 0-0.5
        
        # Peso per posizione
        position_mult = POSITION_WEIGHT.get(player.position, 1.0)
        
        # Peso per minuti giocati (giocatori chiave impattano di più)
        total_minutes = getattr(team_stats, "played", 1) * 90 if team_stats else 27 * 90
        minutes_ratio = player.minutes_played / total_minutes if total_minutes > 0 else 0.5
        
        # Forma recente
        form_mult = 1.0
        if player.form_rating:
            form_mult = player.form_rating / 7.0  # Normalizza ~7 → 1.0
        
        # Calcola impatto totale di questo giocatore
        player_impact = base_impact * position_mult * minutes_ratio * form_mult
        total_impact += player_impact
    
    # Converte impatto in fattore moltiplicativo
    # Ogni giocatore chiave assente riduce forza del 5-10%
    impact_factor = max(0.7, 1.0 - (total_impact * 0.15))
    
    logger.debug(f"Team strength impact: {len(all_unavailable)} unavailable → factor {impact_factor:.3f}")
    
    return impact_factor


def get_injury_summary(unavailable: Dict[str, List[Player]]) -> str:
    """
    Genera un riassunto testuale degli indisponibili.
    
    Returns:
        Es: "3 infortunati (Leao, Theo, Maignan), 1 squalificato (Tomori)"
    """
    injured = unavailable.get("injured", [])
    suspended = unavailable.get("suspended", [])
    
    parts = []
    
    if injured:
        names = ", ".join([p.name for p in injured[:3]])
        if len(injured) > 3:
            names += f" (+{len(injured)-3})"
        parts.append(f"{len(injured)} infortunati ({names})")
    
    if suspended:
        names = ", ".join([p.name for p in suspended[:3]])
        if len(suspended) > 3:
            names += f" (+{len(suspended)-3})"
        parts.append(f"{len(suspended)} squalificati ({names})")
    
    if not parts:
        return "Nessun indisponibile"
    
    return "; ".join(parts)


async def update_suspension_after_match(
    db: AsyncSession,
    match_id: int,
    yellow_cards: Dict[str, List[str]] = None,
    red_cards: Dict[str, List[str]] = None
) -> int:
    """
    Aggiorna squalifiche dopo una partita giocata.
    - Incrementa matches_served per squalifiche attive
    - Crea nuove squalifiche per espulsioni/accumulo ammonizioni
    
    Args:
        match_id: ID partita
        yellow_cards: {"home": ["Player1", "Player2"], "away": [...]}
        red_cards: {"home": ["Player3"], "away": [...]}
    
    Returns:
        Numero di squalifiche aggiornate/create
    """
    count = 0
    
    try:
        # TODO: Implementa logica per aggiornare squalifiche
        # - Trova giocatori con squalifiche attive
        # - Incrementa matches_served
        # - Chiudi squalifiche completate
        # - Crea nuove per espulsioni
        
        await db.commit()
        
    except Exception as e:
        logger.error(f"Error updating suspensions: {e}")
        await db.rollback()
    
    return count
