from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # App
    APP_NAME: str = "Workflow Automation Engine"
    APP_ENV: Literal["local", "test", "production"] = "local"
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    API_KEY: SecretStr = Field(min_length=16)

    # Database
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str
    POSTGRES_PASSWORD: SecretStr
    POSTGRES_DB: str
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 10
    DB_ECHO: bool = False

    # LLM
    MOCK_LLM: bool = True
    LLM_PROVIDER: Literal["gemini", "groq"] = "gemini"
    LLM_API_KEY: SecretStr | None = None
    LLM_DEFAULT_MODEL: str = "gemini-2.5-flash"
    LLM_TIMEOUT_SECONDS: float = 30.0
    LLM_MAX_RETRIES: int = 4
    LLM_BACKOFF_BASE_SECONDS: float = 1.0

    # Webhook delivery
    WEBHOOK_TIMEOUT_SECONDS: float = 10.0
    WEBHOOK_MAX_ATTEMPTS: int = 4
    WEBHOOK_BACKOFF_BASE_SECONDS: float = 1.0
    ALLOW_PRIVATE_WEBHOOKS: bool = False

    # Maintenance
    STUCK_ITEM_TIMEOUT_MINUTES: int = 10

    # Telegram (Human-in-the-Loop)
    TELEGRAM_BOT_TOKEN: SecretStr | None = None
    TELEGRAM_MANAGER_CHAT_ID: int | None = None

    @model_validator(mode="after")
    def _require_llm_key_when_not_mock(self) -> "Settings":
        if not self.MOCK_LLM and not (self.LLM_API_KEY and self.LLM_API_KEY.get_secret_value()):
            raise ValueError("LLM_API_KEY is required when MOCK_LLM=false")
        return self

    @property
    def database_url(self) -> URL:
        return URL.create(
            drivername="postgresql+asyncpg",
            username=self.POSTGRES_USER,
            password=self.POSTGRES_PASSWORD.get_secret_value(),
            host=self.POSTGRES_HOST,
            port=self.POSTGRES_PORT,
            database=self.POSTGRES_DB,
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()