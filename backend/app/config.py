# backend/app/config.py
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT_DIR / ".env", extra="ignore")

    database_url: str
    jwt_secret: str
    test_database_url: str | None = None
    access_token_expire_minutes: int = 30


settings = Settings()  # type: ignore[call-arg]
