from collections.abc import Iterator
from pathlib import Path

import pytest
from pymongo.database import Database

from squaredle_perf.cli import main
from squaredle_perf.config import get_config
from squaredle_perf.store import Doc


@pytest.fixture
def configured(
    monkeypatch: pytest.MonkeyPatch, mongo_uri: str, db: Database[Doc]
) -> Iterator[None]:
    monkeypatch.setenv("MONGO_URI", mongo_uri)
    monkeypatch.setenv("MONGO_DATABASE", db.name)
    get_config.cache_clear()
    yield
    get_config.cache_clear()


@pytest.mark.usefixtures("configured")
def test_migrate_applies_then_reports_up_to_date(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["migrate"]) == 0
    assert capsys.readouterr().out == "applied: 1, 2\n"
    assert main(["migrate"]) == 0
    assert capsys.readouterr().out == "up to date\n"


def test_migrate_without_a_uri_exits_1(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # Set, not removed: a real variable wins over any .env on this machine.
    monkeypatch.setenv("MONGO_URI", "")
    get_config.cache_clear()
    assert main(["migrate"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "MONGO_URI" in captured.err
    get_config.cache_clear()


def test_bench_without_word_lists_exits_1(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("SQUAREDLE_WORDLIST_DIR", str(tmp_path))
    get_config.cache_clear()
    assert main(["bench"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "word lists" in captured.err
    get_config.cache_clear()


def test_ingest_reports_a_file_that_cannot_be_read(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    assert main(["ingest", str(tmp_path / "missing.json")]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "cannot read" in captured.err
