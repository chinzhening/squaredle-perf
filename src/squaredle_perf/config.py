from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]  # repo root


class Config(BaseSettings):
    """Runtime settings, sourced from .env at the repo root - see .env.example.

    Real environment variables win over .env entries, so CI can inject secrets
    without writing a file.
    """

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    MONGO_URI: SecretStr = SecretStr("")
    MONGO_DATABASE: str = "squaredle_perf"

    def require_mongo_uri(self) -> str:
        """The URI, or a clear error before any work starts."""
        uri = self.MONGO_URI.get_secret_value()
        if not uri:
            raise ValueError("MONGO_URI is not set. Copy .env.example to .env.")
        return uri


@lru_cache(maxsize=1)
def get_config() -> Config:
    """The process-wide settings, built on first use."""
    return Config()
