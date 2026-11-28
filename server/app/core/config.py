from datetime import UTC, datetime
from pathlib import Path

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

SERVER_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = SERVER_ROOT.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(REPO_ROOT / ".env", SERVER_ROOT / ".env"), extra="ignore")

    database_url: str
    session_secret: SecretStr
    web_origin: str = "http://localhost:3000"
    seed_path: Path = REPO_ROOT / "assessment" / "seed.json"
    app_now: datetime = datetime(2026, 11, 11, 15, 0, tzinfo=UTC)
    log_level: str = "INFO"
    slow_request_ms: int = 500
    write_limit: int = 20
    write_limit_seconds: int = 10

    @field_validator("app_now")
    @classmethod
    def read_app_now_as_utc(cls, value: datetime) -> datetime:
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


settings = Settings()
