from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "MirrorLoop"
    app_env: str = "development"
    cors_origins: str = "http://localhost:3000"
    database_url: str = (
        "postgresql+asyncpg://mirrorloop:mirrorloop_dev_password@localhost:5432/mirrorloop"
    )
    database_url_sync: str = (
        "postgresql+psycopg://mirrorloop:mirrorloop_dev_password@localhost:5432/mirrorloop"
    )
    sqlite_db_path: str = "data/private/mirrorloop.db"
    demo_mode: bool = False

    # Optional security hardening (empty api_key keeps local dev friction-free)
    mirror_api_key: str = ""
    mirror_rate_limit_per_min: int = 120

    # Calm Mirror alert guardrails
    mirror_cooldown_minutes: int = 45
    mirror_max_alerts_per_day: int = 4

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
