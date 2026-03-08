from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    APP_NAME: str = "SerieAI Prediction API"
    DEBUG: bool = False
    CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://localhost:3001"]

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://seriea:seriea@localhost:5432/seriea_db"
    DATABASE_SYNC_URL: str = "postgresql://seriea:seriea@localhost:5432/seriea_db"

    # Scraper
    SERIE_A_BASE_URL: str = "https://www.legaseriea.it"
    SCRAPE_INTERVAL_HOURS: int = 6

    # Cache TTL in seconds
    CACHE_TTL_MATCHES: int = 3600
    CACHE_TTL_STANDINGS: int = 3600
    CACHE_TTL_PREDICTIONS: int = 1800

    class Config:
        env_file = ".env"


settings = Settings()
