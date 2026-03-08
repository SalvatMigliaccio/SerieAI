from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import matches, predictions, standings, accuracy
from app.core.config import settings
from app.db.database import create_tables
from app.jobs.scheduler import start_scheduler, sync_matches_and_results, sync_standings, generate_predictions

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting SerieAI API...")
    await create_tables()
    logger.info("DB tables ready")
    try:
        await sync_matches_and_results()
        await sync_standings()
        await generate_predictions()
    except Exception as e:
        logger.warning(f"Initial sync failed: {e}")
    start_scheduler()
    yield
    from app.jobs.scheduler import scheduler
    if scheduler.running:
        scheduler.shutdown(wait=False)


app = FastAPI(
    title="SerieAI Prediction API",
    description="AI-powered Serie A match prediction platform",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(matches.router,     prefix="/api/matches",     tags=["matches"])
app.include_router(predictions.router, prefix="/api/predictions", tags=["predictions"])
app.include_router(standings.router,   prefix="/api/standings",   tags=["standings"])
app.include_router(accuracy.router,    prefix="/api/accuracy",    tags=["accuracy"])


@app.get("/health")
async def health():
    return {"status": "ok", "version": "2.0.0"}
