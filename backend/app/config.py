from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "DataStraw Smart Roster Management System"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"

    # Defaults to local SQLite for zero-config local runs; set postgresql+psycopg2://... for Postgres/Supabase
    DATABASE_URL: str = "sqlite:///./smart_roster.db"

    JWT_SECRET_KEY: str = "datastraw-smart-roster-super-secret-key-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 720  # 12 hours

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"
    AUTO_SEED: bool = True

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
