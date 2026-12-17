import pytest
from pydantic_settings import SettingsConfigDict

from squaredle_perf.config import Config


class NoEnvFile(Config):
    """Ignores .env, so a developer's own file cannot leak into a test."""

    model_config = SettingsConfigDict(env_file=None)


def test_the_uri_is_required(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MONGO_URI", raising=False)
    with pytest.raises(ValueError, match="MONGO_URI"):
        NoEnvFile().require_mongo_uri()


def test_the_database_defaults_to_squaredle_perf(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("MONGO_DATABASE", raising=False)
    assert NoEnvFile().MONGO_DATABASE == "squaredle_perf"
