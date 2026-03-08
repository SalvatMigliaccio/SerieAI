"""
Daily APScheduler jobs:

1. sync_matches_and_results  – runs every 6 hours
   - Scrapes upcoming matches from legaseriea.it
   - Updates finished match scores
   - Evaluates predictions for newly finished matches

2. sync_standings             – runs every 6 hours
   - Scrapes current standings and persists to DB

3. generate_predictions       – runs after sync_matches
   - Generates / refreshes predictions for all upcoming matches
"""
import logging
from datetime import datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from app.db.database import AsyncSessionLocal
from app.db import repository as repo
from app.scrapers.serie_a import scrape_matches, scrape_standings
from app.services.prediction_engine import predict_match
from app.core.cache import cache

logger = logging.getLogger(__name__)
scheduler = AsyncIOScheduler(timezone="Europe/Rome")


async def sync_matches_and_results():
    """
    Fetch fresh match data, persist to DB, save results, evaluate finished predictions.
    MIGLIORATO: Ora salva statistiche dettagliate e risultati partite terminate.
    """
    logger.info(f"[job] sync_matches_and_results started at {datetime.utcnow()}")
    try:
        scraped = await scrape_matches()
        async with AsyncSessionLocal() as db:
            for m_data in scraped:
                # Convert Pydantic → dict
                d = m_data.model_dump()
                await repo.upsert_match(db, d)

            await db.commit()

            # NUOVO: Salva risultati partite terminate
            from app.services.match_results import sync_finished_matches
            result_stats = await sync_finished_matches(db)
            logger.info(f"[job] Match results: {result_stats}")

        # Bust cache
        cache.invalidate("matches:all")
        cache.invalidate("predictions:upcoming")
        logger.info(f"[job] sync_matches done – {len(scraped)} matches processed")
    except Exception as e:
        logger.error(f"[job] sync_matches_and_results failed: {e}", exc_info=True)


async def sync_standings():
    """Fetch standings and persist to DB, considerando le partite già giocate."""
    logger.info("[job] sync_standings started")
    try:
        # Prima ottieni le partite per aggiornare le statistiche
        async with AsyncSessionLocal() as db:
            all_matches = await repo.get_all_matches(db)
            
            # Converti ORM a schema
            from app.models.schemas import Match as MatchSchema
            matches_schema = []
            for m in all_matches:
                matches_schema.append(MatchSchema(
                    match_id=m.match_id,
                    matchday=m.matchday,
                    date=m.date,
                    time=m.time,
                    home_team=m.home_team,
                    away_team=m.away_team,
                    home_team_code=m.home_team_code,
                    away_team_code=m.away_team_code,
                    home_goals=m.home_goals,
                    away_goals=m.away_goals,
                    status=m.status,
                ))
        
        # Scrape standings e aggiorna con partite giocate
        scraped = await scrape_standings(matches=matches_schema)
        
        async with AsyncSessionLocal() as db:
            # Use matchday derived from most recent finished match
            finished = await repo.get_all_matches(db, status="finished")
            matchday = max((m.matchday for m in finished), default=28)

            for s_data in scraped:
                d = s_data.model_dump()
                await repo.upsert_standing(db, d, matchday)
            await db.commit()

        cache.invalidate("standings:all")
        logger.info(f"[job] sync_standings done – {len(scraped)} teams updated")
    except Exception as e:
        logger.error(f"[job] sync_standings failed: {e}", exc_info=True)


async def generate_predictions():
    """Create or refresh AI predictions for all upcoming matches."""
    logger.info("[job] generate_predictions started")
    try:
        async with AsyncSessionLocal() as db:
            upcoming = await repo.get_upcoming_matches(db)
            count = 0
            for match in upcoming:
                home_standing = await repo.get_standing_by_team_code(db, match.home_team_code)
                away_standing = await repo.get_standing_by_team_code(db, match.away_team_code)

                # Convert ORM → dict-like for prediction engine
                home_stats = _standing_to_stats(home_standing)
                away_stats = _standing_to_stats(away_standing)

                from app.models.schemas import Match as MatchSchema
                match_schema = MatchSchema(
                    match_id=match.match_id,
                    matchday=match.matchday,
                    date=match.date,
                    time=match.time,
                    home_team=match.home_team,
                    away_team=match.away_team,
                    home_team_code=match.home_team_code,
                    away_team_code=match.away_team_code,
                    status=match.status,
                )
                pred = predict_match(match_schema, home_stats, away_stats)

                pred_dict = {
                    "home_win_probability": pred.home_win_probability,
                    "draw_probability": pred.draw_probability,
                    "away_win_probability": pred.away_win_probability,
                    "predicted_score": pred.predicted_score,
                    "over25_probability": pred.over25_probability,
                    "btts_probability": pred.btts_probability,
                    "confidence": pred.confidence,
                    "model_version": pred.model_version,
                    "features_used": pred.features_used,
                    # Determine predicted result from highest prob
                    "predicted_result": max(
                        {"home": pred.home_win_probability,
                         "draw": pred.draw_probability,
                         "away": pred.away_win_probability},
                        key=lambda k: {"home": pred.home_win_probability,
                                       "draw": pred.draw_probability,
                                       "away": pred.away_win_probability}[k]
                    ),
                }
                await repo.upsert_prediction(db, match, pred_dict)
                count += 1

            await db.commit()
        cache.invalidate("predictions:upcoming")
        logger.info(f"[job] generate_predictions done – {count} predictions")
    except Exception as e:
        logger.error(f"[job] generate_predictions failed: {e}", exc_info=True)


def _standing_to_stats(standing):
    """Convert Standing ORM model to a simple namespace for the prediction engine."""
    if not standing:
        return None

    class _Stats:
        pass

    s = _Stats()
    s.points = standing.points
    s.form = standing.form_list
    s.goals_per_game = standing.goals_per_game
    s.conceded_per_game = standing.conceded_per_game
    s.position = standing.position
    return s


def start_scheduler():
    """Register and start all scheduled jobs."""
    # Full sync every 6 hours starting at midnight
    scheduler.add_job(
        sync_matches_and_results,
        CronTrigger(hour="0,6,12,18", minute=30, timezone="Europe/Rome"),
        id="sync_matches",
        replace_existing=True,
        misfire_grace_time=300,
    )
    scheduler.add_job(
        sync_standings,
        CronTrigger(hour="0,6,12,18", minute=35, timezone="Europe/Rome"),
        id="sync_standings",
        replace_existing=True,
        misfire_grace_time=300,
    )
    scheduler.add_job(
        generate_predictions,
        CronTrigger(hour="0,6,12,18", minute=40, timezone="Europe/Rome"),
        id="generate_predictions",
        replace_existing=True,
        misfire_grace_time=300,
    )
    
    # NUOVO: Sync infortuni e dati esterni ogni 12 ore
    scheduler.add_job(
        sync_external_data,
        CronTrigger(hour="2,14", minute=0, timezone="Europe/Rome"),
        id="sync_external_data",
        replace_existing=True,
        misfire_grace_time=600,
    )

    logger.info("Scheduler jobs registered")
    scheduler.start()
    logger.info("Scheduler started")


async def sync_external_data():
    """
    NUOVO: Sincronizza dati da API esterne (infortuni, statistiche giocatori, ecc).
    """
    logger.info("[job] sync_external_data started")
    try:
        from app.scrapers.external_apis import sync_all_external_data
        from app.services.injuries_service import sync_injuries_from_api
        
        # Sync dati da football-data.org e API-Football
        stats = await sync_all_external_data()
        logger.info(f"[job] External data synced: {stats}")
        
        # Sync infortuni
        async with AsyncSessionLocal() as db:
            injury_count = await sync_injuries_from_api(db)
            logger.info(f"[job] Synced {injury_count} injuries")
        
        cache.invalidate("injuries:all")
        logger.info("[job] sync_external_data complete")
        
    except Exception as e:
        logger.error(f"[job] sync_external_data failed: {e}", exc_info=True)
    # Refresh predictions every day at 9:00 AM Rome time (after overnight scores)
    scheduler.add_job(
        generate_predictions,
        CronTrigger(hour=9, minute=0, timezone="Europe/Rome"),
        id="gen_predictions",
        replace_existing=True,
        misfire_grace_time=300,
    )
    scheduler.start()
    logger.info("APScheduler started")
