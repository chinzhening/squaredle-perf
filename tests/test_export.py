"""Export tests, run against a real MongoDB."""

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from bson import ObjectId
from pymongo.database import Database

from squaredle_perf.export import ExportError, build_series, export, pick_machine
from squaredle_perf.migrations import migrate
from squaredle_perf.store import Doc

KEY = "load_and_solve/sparse/express-3x3-a"
A, B, C = "a" * 40, "b" * 40, "c" * 40


def add_machine(db: Database[Doc], name: str = "laptop") -> None:
    db["machines"].insert_one(
        {
            "_id": name,
            "first_seen": datetime.now(UTC),
            "cpu": "test cpu",
            "cores": 4,
            "kernel": "6.1",
        }
    )


def add_commit(db: Database[Doc], sha: str, day: int) -> None:
    db["commits"].insert_one(
        {
            "_id": sha,
            "committed_at": datetime(2026, 1, day, tzinfo=UTC),
            "subject": f"commit {day}",
        }
    )


def add_result(
    db: Database[Doc],
    sha: str,
    value: float,
    *,
    metric: str = "time",
    harness: int = 1,
    board_hash: str = "h1",
    machine: str = "laptop",
) -> None:
    what, solver, board = KEY.split("/")
    db["results"].insert_one(
        {
            "key": KEY,
            "what": what,
            "solver": solver,
            "board": board,
            "metric": metric,
            "unit": "ms" if metric == "time" else "ratio",
            "value": value,
            "harness_version": harness,
            "board_hash": board_hash,
            "commit": sha,
            "machine": machine,
            "run": ObjectId(),
        }
    )


@pytest.fixture
def seeded(db: Database[Doc]) -> Database[Doc]:
    migrate(db)
    add_machine(db)
    for day, sha in enumerate((A, B, C), start=1):
        add_commit(db, sha, day)
    return db


def points(db: Database[Doc]) -> list[Doc]:
    data = build_series(db, pick_machine(db, "laptop"))
    return list(data["series"][KEY]["points"])


def test_points_follow_commit_date_not_insert_order(seeded: Database[Doc]) -> None:
    add_result(seeded, B, 2.0)
    add_result(seeded, A, 1.0)
    add_result(seeded, C, 3.0)
    assert [(p["commit"], p["value"]) for p in points(seeded)] == [
        (A, 1.0),
        (B, 2.0),
        (C, 3.0),
    ]


def test_noise_is_attached_when_there_is_some(seeded: Database[Doc]) -> None:
    add_result(seeded, A, 1.0)
    add_result(seeded, A, 0.05, metric="time_cv")
    add_result(seeded, B, 2.0)
    assert [p["cv"] for p in points(seeded)] == [0.05, None]


def test_only_the_newest_harness_is_charted(seeded: Database[Doc]) -> None:
    add_result(seeded, A, 9.0, harness=1)
    add_result(seeded, B, 3.0, harness=2)
    assert [p["commit"] for p in points(seeded)] == [B]


def test_a_changed_board_file_starts_the_line_again(seeded: Database[Doc]) -> None:
    add_result(seeded, A, 9.0, board_hash="old")
    add_result(seeded, B, 3.0, board_hash="new")
    assert [p["commit"] for p in points(seeded)] == [B]


def test_other_machines_are_left_out(seeded: Database[Doc]) -> None:
    add_machine(seeded, "desktop")
    add_result(seeded, A, 1.0)
    add_result(seeded, A, 5.0, machine="desktop")
    assert [p["value"] for p in points(seeded)] == [1.0]


def test_a_key_with_only_noise_is_skipped(seeded: Database[Doc]) -> None:
    add_result(seeded, A, 0.1, metric="time_cv")
    assert build_series(seeded, pick_machine(seeded, "laptop"))["series"] == {}


def test_no_machines_is_an_error(db: Database[Doc]) -> None:
    with pytest.raises(ExportError, match="no machines"):
        pick_machine(db, None)


def test_one_machine_needs_no_choice(seeded: Database[Doc]) -> None:
    assert pick_machine(seeded, None)["_id"] == "laptop"


def test_several_machines_need_a_choice(seeded: Database[Doc]) -> None:
    add_machine(seeded, "desktop")
    with pytest.raises(ExportError, match="--machine"):
        pick_machine(seeded, None)
    assert pick_machine(seeded, "desktop")["_id"] == "desktop"


def test_an_unknown_machine_is_an_error(seeded: Database[Doc]) -> None:
    with pytest.raises(ExportError, match="unknown machine"):
        pick_machine(seeded, "nope")


def test_export_writes_the_file(seeded: Database[Doc], tmp_path: Path) -> None:
    add_result(seeded, A, 1.0)
    out = tmp_path / "nested" / "series.json"
    export(seeded, "laptop", out)
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["format"] == 1
    assert data["machine"]["id"] == "laptop"
    series = data["series"][KEY]
    assert series["unit"] == "ms"
    assert series["points"][0]["date"] == "2026-01-01T00:00:00Z"
    assert series["points"][0]["subject"] == "commit 1"


def test_spread_is_attached_when_there_is_some(seeded: Database[Doc]) -> None:
    add_result(seeded, A, 1.0)
    add_result(seeded, A, 0.04, metric="time_spread")
    add_result(seeded, B, 2.0)
    assert [p["spread"] for p in points(seeded)] == [0.04, None]


def add_counter(
    db: Database[Doc],
    sha: str,
    value: float,
    *,
    metric: str = "nodes",
    unit: str = "nodes",
    harness: int = 1,
) -> None:
    db["results"].insert_one(
        {
            "key": "footprint/flat",
            "what": "footprint",
            "solver": "flat",
            "metric": metric,
            "unit": unit,
            "value": value,
            "harness_version": harness,
            "commit": sha,
            "machine": "laptop",
            "run": ObjectId(),
        }
    )


def test_counters_are_exported_as_their_latest_value(seeded: Database[Doc]) -> None:
    add_counter(seeded, A, 1000.0)
    add_counter(seeded, B, 2000.0)
    add_counter(seeded, B, 2.5, metric="serialized_mib", unit="MiB")
    data = build_series(seeded, pick_machine(seeded, "laptop"))
    assert data["series"] == {}
    assert data["counters"]["footprint/flat"] == {
        "nodes": {"unit": "nodes", "value": 2000.0, "commit": B},
        "serialized_mib": {"unit": "MiB", "value": 2.5, "commit": B},
    }


def test_a_newer_harness_wins_over_a_newer_commit(seeded: Database[Doc]) -> None:
    add_counter(seeded, A, 1000.0, harness=2)
    add_counter(seeded, B, 9999.0, harness=1)
    data = build_series(seeded, pick_machine(seeded, "laptop"))
    assert data["counters"]["footprint/flat"]["nodes"]["value"] == 1000.0


def test_time_metrics_are_not_counters(seeded: Database[Doc]) -> None:
    add_result(seeded, A, 1.0)
    add_result(seeded, A, 0.05, metric="time_cv")
    assert build_series(seeded, pick_machine(seeded, "laptop"))["counters"] == {}


def test_a_key_without_a_board_is_charted_too(seeded: Database[Doc]) -> None:
    seeded["results"].insert_one(
        {
            "key": "build/flat",
            "what": "build",
            "solver": "flat",
            "metric": "time",
            "unit": "ms",
            "value": 7.0,
            "harness_version": 1,
            "commit": A,
            "machine": "laptop",
            "run": ObjectId(),
        }
    )
    series = build_series(seeded, pick_machine(seeded, "laptop"))["series"][
        "build/flat"
    ]
    assert series["solver"] == "flat"
    assert series["board"] is None
    assert series["board_hash"] is None
    assert [p["value"] for p in series["points"]] == [7.0]


def test_points_say_how_many_runs_they_come_from(seeded: Database[Doc]) -> None:
    run = ObjectId()
    seeded["runs"].insert_one(
        {
            "_id": run,
            "commit": A,
            "machine": "laptop",
            "started_at": datetime(2026, 1, 1, tzinfo=UTC),
            "harness_version": 1,
            "runs": 5,
            "repetitions": 10,
        }
    )
    add_result(seeded, A, 1.0)
    add_result(seeded, B, 2.0)
    seeded["results"].update_many({"commit": A}, {"$set": {"run": run}})
    first, second = points(seeded)
    assert (first["runs"], first["repetitions"]) == (5, 10)
    assert (second["runs"], second["repetitions"]) == (None, None)
