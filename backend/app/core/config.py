from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="FF_", env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://fightfinder:fightfinder@localhost:5432/fightfinder"
    timezone: str = "Europe/Budapest"
    cors_origins: list[str] = ["http://localhost:3000"]
    # Supabase Auth. Legacy projects sign access tokens with HS256 (FF_JWT_SECRET);
    # newer ones use asymmetric keys published at FF_JWT_JWKS_URL. Set one of them.
    jwt_secret: str | None = None
    jwt_jwks_url: str | None = None
    jwt_audience: str = "authenticated"
    jwt_issuer: str | None = None
    # Emails that are promoted to platform admin on first login.
    admin_emails: list[str] = []
    # Public base URL for links in calendar feeds
    public_api_url: str = "http://localhost:8000"
    # Public web app URL (links in e-mails and push notifications)
    public_web_url: str = "http://localhost:3000"
    # Background jobs. Without a broker, notifications are delivered in-process.
    redis_url: str | None = None
    # E-mail: "auto" uses Resend when FF_RESEND_API_KEY is set, otherwise logs messages.
    email_backend: str = "auto"  # auto | resend | console | memory
    resend_api_key: str | None = None
    email_from: str = "FightFinder <noreply@fightfinder.hu>"
    # Web Push (VAPID). Generate with `python -m app.modules.notifications.vapid`.
    vapid_private_key: str | None = None
    vapid_subject: str | None = None
    # OpenTripPlanner GraphQL endpoint, e.g. http://otp:8080/otp/gtfs/v1
    otp_url: str | None = None
    # Collector politeness defaults
    collector_user_agent: str = "FightFinderBot/0.1 (+https://fightfinder.hu/bot)"
    collector_timeout_seconds: float = 15.0
    collector_max_bytes: int = 5_000_000


@lru_cache
def get_settings() -> Settings:
    return Settings()
