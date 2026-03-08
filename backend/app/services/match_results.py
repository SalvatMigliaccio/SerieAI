"""
Servizio per gestire risultati partite terminate e salvarli nel DB.
Include salvataggio statistiche dettagliate e aggiornamento predizioni.
"""
import logging
from datetime import datetime
from typing import Optional, Dict
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Match, MatchResult, Prediction
from app.scrapers.external_apis import get_match_statistics_from_api_football

logger = logging.getLogger(__name__)


async def save_match_result(db: AsyncSession, match: Match, detailed_stats: Optional[Dict] = None) -> bool:
    """
    Salva il risultato di una partita terminata.
    
    Args:
        db: Database session
        match: Match ORM object (deve avere status='finished' e gol)
        detailed_stats: Statistiche extra da API esterne (opzionale)
    
    Returns:
        True se salvato con successo
    """
    try:
        if match.status != "finished" or match.home_goals is None:
            logger.warning(f"Match {match.match_id} not finished yet, skipping result save")
            return False
        
        # Controlla se esiste già
        existing = await db.execute(
            db.query(MatchResult).filter(MatchResult.match_id == match.id)
        )
        if existing.scalar_one_or_none():
            logger.debug(f"Match result already exists for {match.match_id}")
            return True
        
        # Crea nuovo record risultato
        result = MatchResult(
            match_id=match.id,
            source="system"
        )
        
        # Se abbiamo statistiche dettagliate, aggiungile
        if detailed_stats:
            # Assuming detailed_stats has structure from API-Football
            home_stats = detailed_stats.get("home_stats", {})
            away_stats = detailed_stats.get("away_stats", {})
            
            result.home_possession = _safe_int(home_stats.get("possession"))
            result.away_possession = _safe_int(away_stats.get("possession"))
            result.home_shots = _safe_int(home_stats.get("shots_total"))
            result.away_shots = _safe_int(away_stats.get("shots_total"))
            result.home_shots_on_target = _safe_int(home_stats.get("shots_on_target"))
            result.away_shots_on_target = _safe_int(away_stats.get("shots_on_target"))
            result.home_corners = _safe_int(home_stats.get("corners"))
            result.away_corners = _safe_int(away_stats.get("corners"))
            result.home_fouls = _safe_int(home_stats.get("fouls"))
            result.away_fouls = _safe_int(away_stats.get("fouls"))
            result.home_yellow_cards = _safe_int(home_stats.get("yellow_cards"))
            result.away_yellow_cards = _safe_int(away_stats.get("yellow_cards"))
            result.home_red_cards = _safe_int(home_stats.get("red_cards"))
            result.away_red_cards = _safe_int(away_stats.get("red_cards"))
            result.home_xg = _safe_float(home_stats.get("expected_goals"))
            result.away_xg = _safe_float(away_stats.get("expected_goals"))
            result.source = detailed_stats.get("source", "external_api")
        
        db.add(result)
        await db.commit()
        
        logger.info(f"✓ Saved match result: {match.home_team} {match.home_goals}-{match.away_goals} {match.away_team}")
        return True
        
    except Exception as e:
        logger.error(f"Error saving match result: {e}")
        await db.rollback()
        return False


async def evaluate_prediction_accuracy(db: AsyncSession, match: Match) -> bool:
    """
    Valuta l'accuratezza della predizione dopo che la partita è finita.
    Aggiorna il record Prediction con actual_result e is_correct.
    """
    try:
        if match.status != "finished" or match.home_goals is None:
            return False
        
        # Trova la predizione
        prediction = await db.execute(
            db.query(Prediction).filter(Prediction.match_id == match.id)
        )
        pred = prediction.scalar_one_or_none()
        
        if not pred:
            logger.warning(f"No prediction found for match {match.match_id}")
            return False
        
        # Se già valutata, skip
        if pred.evaluated_at:
            return True
        
        # Determina risultato reale
        if match.home_goals > match.away_goals:
            actual = "home"
        elif match.home_goals < match.away_goals:
            actual = "away"
        else:
            actual = "draw"
        
        pred.actual_result = actual
        
        # Determina risultato predetto (già dovrebbe essere salvato, ma ricontrolla)
        if not pred.predicted_result:
            if pred.home_win_probability > pred.draw_probability and pred.home_win_probability > pred.away_win_probability:
                pred.predicted_result = "home"
            elif pred.away_win_probability > pred.draw_probability and pred.away_win_probability > pred.home_win_probability:
                pred.predicted_result = "away"
            else:
                pred.predicted_result = "draw"
        
        # Valuta correttezza
        pred.is_correct = (pred.predicted_result == pred.actual_result)
        
        # Valuta Over 2.5
        total_goals = match.home_goals + match.away_goals
        pred.over25_correct = (total_goals > 2.5 and pred.over25_probability >= 0.5) or \
                              (total_goals <= 2.5 and pred.over25_probability < 0.5)
        
        # Valuta BTTS (Both Teams To Score)
        both_scored = match.home_goals > 0 and match.away_goals > 0
        pred.btts_correct = (both_scored and pred.btts_probability >= 0.5) or \
                           (not both_scored and pred.btts_probability < 0.5)
        
        pred.evaluated_at = datetime.utcnow()
        
        await db.commit()
        
        result_emoji = "✅" if pred.is_correct else "❌"
        logger.info(f"{result_emoji} Prediction evaluated: {match.match_id} - Predicted: {pred.predicted_result}, Actual: {actual}")
        
        return True
        
    except Exception as e:
        logger.error(f"Error evaluating prediction: {e}")
        await db.rollback()
        return False


async def sync_finished_matches(db: AsyncSession) -> Dict[str, int]:
    """
    Trova tutte le partite finite e salva i loro risultati.
    Valuta anche le predizioni.
    
    Returns:
        Dict con contatori: {saved: X, evaluated: X}
    """
    stats = {"saved": 0, "evaluated": 0, "errors": 0}
    
    try:
        # Trova partite finite
        result = await db.execute(
            db.query(Match).filter(Match.status == "finished")
        )
        finished_matches = result.scalars().all()
        
        logger.info(f"Found {len(finished_matches)} finished matches")
        
        for match in finished_matches:
            # Salva risultato
            if await save_match_result(db, match):
                stats["saved"] += 1
            
            # Valuta predizione
            if await evaluate_prediction_accuracy(db, match):
                stats["evaluated"] += 1
        
        logger.info(f"Sync finished matches complete: {stats}")
        
    except Exception as e:
        logger.error(f"Error in sync_finished_matches: {e}")
        stats["errors"] += 1
    
    return stats


def _safe_int(value) -> Optional[int]:
    """Helper per convertire valori in int in modo sicuro."""
    if value is None:
        return None
    try:
        # Rimuovi percentuale se presente
        if isinstance(value, str):
            value = value.replace("%", "")
        return int(value)
    except (ValueError, TypeError):
        return None


def _safe_float(value) -> Optional[float]:
    """Helper per convertire valori in float in modo sicuro."""
    if value is None:
        return None
    try:
        return float(value)
    except (ValueError, TypeError):
        return None
