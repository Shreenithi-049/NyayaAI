from pathlib import Path
from typing import Literal
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache

# Resolve .env relative to the backend_fastapi root, regardless of cwd
_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(_ENV_FILE), env_file_encoding="utf-8", extra="ignore")

    # Database
    DATABASE_URL: str

    # JWT
    JWT_SECRET: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    # App
    APP_NAME: str = "NyayaAI Legal Search Engine"
    APP_ENV: str = "development"
    ALLOWED_ORIGINS: str = "http://localhost:3000"

    # Upload
    MAX_UPLOAD_SIZE_MB: int = 50
    UPLOAD_DIR: str = "uploads"

    # Multilingual semantic search
    MULTILINGUAL_MODEL: str = "BAAI/bge-m3"

    # Local IndicTrans2 translation
    TRANSLATION_GLOSSARY_PATH: str = ""
    TRANSLATION_TIMEOUT_SECONDS: float = Field(default=100.0, gt=0, le=100)
    TRANSLATION_MAX_PENDING: int = Field(default=4, ge=1, le=8)
    TRANSLATION_DEVICE: Literal["auto", "cpu", "cuda"] = "auto"
    TRANSLATION_EN_INDIC_DIR: str = ""
    TRANSLATION_INDIC_EN_DIR: str = ""
    TRANSLATION_INDIC_INDIC_DIR: str = ""

    # Citizen chat generation and retrieval
    CITIZEN_CHAT_PROVIDER: Literal["openai", "gemini"] = "openai"
    GEMINI_API_KEY: SecretStr = SecretStr("")
    OPENAI_API_KEY: SecretStr = SecretStr("")
    CITIZEN_CHAT_MODEL: str = ""
    CITIZEN_CHAT_TIMEOUT_SECONDS: float = Field(default=20.0, gt=0)
    CITIZEN_CHAT_MIN_SIMILARITY: float = Field(default=0.50, ge=0, le=1)
    CITIZEN_CHAT_REQUESTS_PER_MINUTE: int = Field(default=10, gt=0)

    # Indian Kanoon API
    INDIAN_KANOON_API_TOKEN: str = ""
    IK_FREE_ONLY_TOKEN_SHA256: str = ""

    # eCourtsIndia Partner API; never expose these values to the frontend.
    ECOURTS_API_TOKEN: str = ""
    ECOURTS_PAGE_SIZE: int = Field(default=25, ge=1, le=200)
    ECOURTS_PAGES_PER_SEARCH: int = Field(default=4, ge=1, le=20)
    ECOURTS_ADVOCATE_TARGET: int = Field(default=10, ge=1, le=100)
    ECOURTS_SESSION_PAGES: int = Field(default=40, ge=1, le=200)
    ECOURTS_API_BASE_URL: str = "https://webapi.ecourtsindia.com"

    # Registration email verification; credentials remain backend-only.
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = ""
    SMTP_FROM_NAME: str = "NyayaAI Legal Intelligence"
    SMTP_USE_SSL: bool = False
    SMTP_TIMEOUT_SECONDS: int = 20

    @property
    def allowed_origins_list(self) -> list[str]:
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",")]


@lru_cache
def get_settings() -> Settings:
    return Settings()
