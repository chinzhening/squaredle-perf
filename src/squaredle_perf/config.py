import os
from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]  # repo root


def _default_worktree() -> Path:
    cache = os.environ.get("XDG_CACHE_HOME")
    base = Path(cache) if cache else Path.home() / ".cache"
    return base / "squaredle-perf" / "solver"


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

    # The solver's own clone. Never modified: benchmarks run in a worktree.
    SOLVER_REPO: Path = PROJECT_ROOT.parent / "squaredle-solver"
    WORKTREE_DIR: Path = Field(default_factory=_default_worktree)
    # Same name the solver reads. Empty or unset means <SOLVER_REPO>/cpp/data/wordlists.
    WORDLIST_DIR: Path | None = Field(
        default=None, validation_alias="SQUAREDLE_WORDLIST_DIR"
    )
    # CPU the benchmark is pinned to. Pass --no-pin to the command to skip it.
    BENCH_CPU: int = 2

    @field_validator("WORDLIST_DIR", mode="before")
    @classmethod
    def _empty_is_unset(cls, value: object) -> object:
        return None if value == "" else value

    def wordlist_dir(self) -> Path:
        return self.WORDLIST_DIR or self.SOLVER_REPO / "cpp" / "data" / "wordlists"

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
