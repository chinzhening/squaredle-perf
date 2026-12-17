from datetime import UTC, datetime

import pytest
from pymongo.database import Database

from squaredle_perf.ingest import IngestError, build_documents, ingest
from squaredle_perf.migrations import migrate
from squaredle_perf.store import Doc

SHA = "a" * 40
OTHER = "b" * 40
STARTED = "2026-12-17T23:10:51.072599+00:00"
LATER = "2026-12-18T01:00:00+00:00"


def row(
    run_name: str,
    aggregate: str,
    value: float,
    *,
    unit: str = "us",
    label: str = "board=abc123",
) -> Doc:
    doc: Doc = {
        "name": f"{run_name}_{aggregate}",
        "run_name": run_name,
        "run_type": "aggregate",
        "aggregate_name": aggregate,
        "real_time": value,
        "cpu_time": value,
        "time_unit": unit,
    }
    if label:
        doc["label"] = label
    return doc


def envelope(rows: list[Doc], *, sha: str = SHA, started: str = STARTED) -> Doc:
    return {
        "format": 1,
        "commit": {
            "sha": sha,
            "committed_at": "2026-12-18T11:11:29+13:00",
            "subject": "a commit",
        },
        "machine": {"id": "laptop", "cpu": "a cpu", "cores": 12, "kernel": "7.3"},
        "run": {
            "started_at": started,
            "finished_at": started,
            "harness_version": "1",
            "pinned_cpu": 2,
            "repetitions": 5,
            "filter": None,
            "command": ["bench"],
        },
        "benchmark": {
            "context": {"harness_version": "1", "wordlist_hash": "ff"},
            "benchmarks": rows,
        },
    }


def sparse_rows(median: float = 2720.0) -> list[Doc]:
    name = "load_and_solve/sparse/express-3x3-a"
    return [
        row(name, "mean", 9999.0),
        row(name, "median", median),
        row(name, "stddev", 21.0),
        row(name, "cv", 0.0078),
    ]


def test_the_median_becomes_milliseconds_and_the_cv_is_kept() -> None:
    docs = build_documents(envelope(sparse_rows()))
    by_metric = {doc["metric"]: doc for doc in docs.results}
    assert set(by_metric) == {"time", "time_cv"}
    assert by_metric["time"]["value"] == pytest.approx(2.72)
    assert by_metric["time"]["unit"] == "ms"
    assert by_metric["time_cv"]["value"] == pytest.approx(0.0078)
    assert by_metric["time_cv"]["unit"] == "ratio"


def test_each_row_is_converted_by_its_own_unit() -> None:
    rows = [
        row("read_words", "median", 5.0, unit="ms", label=""),
        row("build/flat", "median", 2.0, unit="s", label=""),
        row("a/b", "median", 3000.0, unit="ns", label=""),
    ]
    values = {d["key"]: d["value"] for d in build_documents(envelope(rows)).results}
    assert values["read_words"] == pytest.approx(5.0)
    assert values["build/flat"] == pytest.approx(2000.0)
    assert values["a/b"] == pytest.approx(0.003)


def test_the_key_is_split_and_the_board_hash_is_read_from_the_label() -> None:
    docs = build_documents(envelope(sparse_rows()))
    doc = next(d for d in docs.results if d["metric"] == "time")
    assert doc["what"] == "load_and_solve"
    assert doc["solver"] == "sparse"
    assert doc["board"] == "express-3x3-a"
    assert doc["board_hash"] == "abc123"
    assert doc["harness_version"] == 1


def test_a_key_without_a_board_has_no_board_fields() -> None:
    docs = build_documents(envelope([row("read_words", "median", 5.0, label="")]))
    doc = docs.results[0]
    assert doc["what"] == "read_words"
    assert not {"solver", "board", "board_hash"} & set(doc)


def test_footprint_rows_are_not_stored() -> None:
    rows = [row("footprint/flat", "median", 1.0, label=""), *sparse_rows()]
    keys = {d["key"] for d in build_documents(envelope(rows)).results}
    assert keys == {"load_and_solve/sparse/express-3x3-a"}


def test_rows_that_are_not_aggregates_are_rejected() -> None:
    raw = row("read_words", "median", 5.0)
    del raw["aggregate_name"]
    with pytest.raises(IngestError, match="aggregate"):
        build_documents(envelope([raw]))


def test_an_unknown_time_unit_is_rejected() -> None:
    with pytest.raises(IngestError, match="unit"):
        build_documents(envelope([row("a/b", "median", 1.0, unit="min")]))


def test_an_unsupported_format_is_rejected() -> None:
    bad = envelope(sparse_rows())
    bad["format"] = 99
    with pytest.raises(IngestError, match="format"):
        build_documents(bad)


def test_dates_are_converted_to_utc() -> None:
    docs = build_documents(envelope(sparse_rows()))
    assert docs.commit["committed_at"] == datetime(2026, 12, 17, 22, 11, 29, tzinfo=UTC)
    assert docs.run["started_at"] == datetime(
        2026, 12, 17, 23, 10, 51, 72000, tzinfo=UTC
    )


def test_ingesting_twice_changes_nothing(db: Database[Doc]) -> None:
    migrate(db)
    data = envelope(sparse_rows())
    first = ingest(db, data)
    assert (first.new, first.updated, first.unchanged) == (2, 0, 0)
    second = ingest(db, data)
    assert (second.new, second.updated, second.unchanged) == (0, 0, 2)
    assert db["commits"].count_documents({}) == 1
    assert db["machines"].count_documents({}) == 1
    assert db["runs"].count_documents({}) == 1
    assert db["results"].count_documents({}) == 2


def test_a_new_bench_of_the_same_commit_replaces_the_values(
    db: Database[Doc],
) -> None:
    migrate(db)
    ingest(db, envelope(sparse_rows(2720.0)))
    again = ingest(db, envelope(sparse_rows(2500.0), started=LATER))
    assert (again.new, again.updated) == (0, 2)
    assert db["runs"].count_documents({}) == 2
    assert db["results"].count_documents({}) == 2
    stored = db["results"].find_one({"metric": "time"})
    assert stored is not None
    assert stored["value"] == pytest.approx(2.5)


def test_a_new_commit_adds_results(db: Database[Doc]) -> None:
    migrate(db)
    ingest(db, envelope(sparse_rows()))
    ingest(db, envelope(sparse_rows(), sha=OTHER, started=LATER))
    assert db["commits"].count_documents({}) == 2
    assert db["results"].count_documents({}) == 4
