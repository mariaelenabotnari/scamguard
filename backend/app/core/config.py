"""Application configuration settings loaded from environment variables."""

import secrets
import threading
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Scamguard API"
    app_version: str = "0.1.0"
    environment: str = "development"
    api_v1_prefix: str = "/api/v1"
    log_level: str = "INFO"
    database_url: str = Field(
        default="postgresql+psycopg://scamguard:scamguard@localhost:5432/scamguard",
        description="Primary PostgreSQL connection string",
    )
    sqlite_path: str = Field(
        default=":memory:",
        description="Local SQLite fallback path for deterministic unit testing and dev runs",
    )
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )
    default_parameter_version: str = "v1.4"
    max_collection_interval_minutes: int = 10
    secret_key: str | None = None
    access_token_expire_minutes: int = Field(default=30, ge=1)
    refresh_token_expire_days: int = Field(default=7, ge=1)
    # The mail server that sends the login codes. Port 465 is encrypted from the start; on other
    # ports encryption is switched on when the server offers it.
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_from: str | None = None
    telegram_api_id: int | None = None
    telegram_api_hash: str | None = None
    telegram_phone: str | None = None
    telegram_session_path: str = "./sessions/scamguard_collector"
    collection_interval_minutes: int = 10
    # Also download a built-in list of Moldovan channels, to suggest the ones that post the same
    # messages as yours. The first download of a channel goes back this many days.
    suggested_channels: bool = True
    suggested_channels_days: int = Field(default=14, ge=1, le=60)
    # Folder with the fine-tuned narrative model; without it posts are grouped but not labelled.
    narrative_model_dir: Path = Path(__file__).resolve().parents[3] / "ml/models/transformer_v2/best"
    # Flags about 4% of ordinary posts in the calibration set. On channels never used in training
    # it finds 30 of 43 narrative posts, and 30 of its 42 flags (71%) are correct.
    # Measure again with ml/tools/eval_heldout.py after training a new model:
    # every model needs its own value. Keep NARRATIVE_FLAG_THRESHOLD in docker-compose.yml the same.
    narrative_flag_threshold: float = Field(default=0.27, gt=0, lt=1)

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @field_validator(
        "telegram_api_id", "telegram_api_hash", "telegram_phone", "secret_key",
        "smtp_host", "smtp_username", "smtp_password", "smtp_from", mode="before"
    )
    @classmethod
    def _blank_to_none(cls, value: object) -> object:
        """Treat empty env values (e.g. `TELEGRAM_API_ID=`) as unset instead of crashing."""
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @property
    def is_production(self) -> bool:
        return self.environment.strip().lower() in ("production", "prod")


def get_settings() -> Settings:
    return Settings()


_BACKEND_DIR = Path(__file__).resolve().parents[2]
_secret_file_lock = threading.Lock()


def _local_secret_file(settings: Settings) -> Path:
    """Next to the database, so logins survive an update that replaces the app's own folder."""
    if settings.sqlite_path in ("", ":memory:"):
        return _BACKEND_DIR / ".secret_key"
    return (_BACKEND_DIR / settings.sqlite_path).parent / ".secret_key"


def resolve_secret_key(settings: Settings, local_file: Path | None = None) -> str:
    """The key that signs login tokens.

    Uses SECRET_KEY when it is a real one. In development a random key is created once and kept
    in a git-ignored file, so there is never a shared default that could be used to forge logins.
    """
    configured = settings.secret_key or ""
    if len(configured.encode("utf-8")) >= 32 and not configured.startswith("change-me"):
        return configured
    if settings.is_production:
        raise RuntimeError("Set SECRET_KEY to a random value of at least 32 characters.")
    local_file = local_file or _local_secret_file(settings)
    # The first requests after a start arrive together; only one of them may create the key.
    with _secret_file_lock:
        if local_file.exists():
            return local_file.read_text(encoding="ascii").strip()
        generated = secrets.token_hex(32)
        local_file.write_text(generated, encoding="ascii")
        return generated
