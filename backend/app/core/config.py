from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = Field(min_length=1)
    jwt_secret_key: SecretStr = Field(min_length=32)
    dataset_storage_dir: Path = Field(
        default_factory=lambda: PROJECT_ROOT / "storage" / "uploads"
    )
    access_token_minutes: int = Field(default=15, ge=1, le=60)
    cookie_secure: bool = True
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])
    resend_api_key: SecretStr | None = None

    @field_validator("cors_origins")
    @classmethod
    def validate_cors_origins(cls, origins: list[str]) -> list[str]:
        normalized = [origin.strip().rstrip("/") for origin in origins]
        if not normalized or any(not origin or origin == "*" for origin in normalized):
            raise ValueError("CORS origins must contain explicit, non-wildcard origins.")
        return normalized


@lru_cache
def get_settings() -> Settings:
    return Settings()
