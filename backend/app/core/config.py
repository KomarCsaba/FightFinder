from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="FF_", env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://fightfinder:fightfinder@localhost:5432/fightfinder"
    timezone: str = "Europe/Budapest"
    cors_origins: list[str] = ["http://localhost:3000"]
    # Collector politeness defaults
    collector_user_agent: str = "FightFinderBot/0.1 (+https://fightfinder.hu/bot)"
    collector_timeout_seconds: float = 15.0
    collector_max_bytes: int = 5_000_000


@lru_cache
def get_settings() -> Settings:
    return Settings()
