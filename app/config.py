"""The one settings class. Values come from the environment and ``.env`` (prefix ``TLLMX_``)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

__all__ = ["APP_DIR", "Settings", "get_settings"]

APP_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    """Start-up settings. Behaviour that changes at runtime lives in the database."""

    model_config = SettingsConfigDict(env_file=".env", env_prefix="TLLMX_", extra="ignore")

    TELEGRAM_BOT_TOKEN: SecretStr | None = None

    NVIDIA_API_KEY: SecretStr | None = Field(
        default=None, validation_alias=AliasChoices("TLLMX_NVIDIA_API_KEY", "NVIDIA_API_KEY")
    )
    LLM_BASE_URL: str = "https://integrate.api.nvidia.com/v1"
    LLM_MODEL: str = "nvidia/nemotron-3-ultra-550b-a55b"
    LLM_TIMEOUT_SECONDS: float = 180.0
    LLM_MAX_RETRIES: int = 2
    LLM_MAX_CONCURRENCY: int = 8
    LLM_RATE_LIMIT_RPM: int = 20
    LLM_BACKOFF_SECONDS: float = 5.0  # first pause after a 429; doubles up to 60 s
    LLM_CONTEXT_TOKENS: int = 32_768
    BUSY_REPLY: str = "I'm getting a lot of messages right now. Please try again in a minute."
    ADMIN_TELEGRAM_IDS: str = ""  # comma-separated user ids allowed to use /hyena_* commands
    CREATOR_TELEGRAM_ID: int | None = None  # the person who made the bot; compared by id only
    CREATOR_NAME: str | None = None  # their name for the soul entry "I was made by ..."
    DEN_PORT: int | None = None  # the Mini App site (plan 10); empty: off. Listens on 127.0.0.1
    DEN_URL: str | None = None  # its public HTTPS address (Cloudflare Tunnel); sets the menu button
    DEN_LINK: str | None = None  # t.me/<bot>/<app> from BotFather /newapp, for groups (optional)
    ADMIN_TOKEN: SecretStr | None = None  # required when WEB_HOST is not a loopback address
    ALLOWED_HOSTS: str = ""  # extra Host header values for the console, comma-separated

    # Seed values: written to the database once, on first start.
    MAX_TOKENS: int = 800_000
    TEMPERATURE: float = 1.0
    TOP_P: float = 0.95
    ENABLE_THINKING: bool = True
    HISTORY_TURNS: int = 6

    GROUP_CONTEXT_MAX_PEOPLE: int = 50  # people listed in the group block of a reply

    MEMORY_TOP_K: int = 5
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    SENTIMENT_MODEL: str = "cardiffnlp/twitter-roberta-base-sentiment-latest"
    TIMEZONE: str = "Europe/London"  # IANA name: current_time default and the diary's "day"

    WEB_HOST: str = "127.0.0.1"
    WEB_PORT: int = 8080
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"

    DATA_DIR: Path = APP_DIR / "data"

    @property
    def ADMIN_IDS(self) -> frozenset[int]:
        return frozenset(int(v) for v in self.ADMIN_TELEGRAM_IDS.split(",") if v.strip())

    @property
    def DB_PATH(self) -> Path:
        return self.DATA_DIR / "hyena.db"

    @property
    def BACKUP_DIR(self) -> Path:
        return self.DATA_DIR / "backups"

    @property
    def MEMORY_DB_PATH(self) -> Path:
        return self.DATA_DIR / "memory_store.db"

    @property
    def LEGACY_ADMIN_DB_PATH(self) -> Path:
        """The first attempt's database; read once by ``scripts/import_admin_db.py``."""
        return self.DATA_DIR / "admin.db"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
