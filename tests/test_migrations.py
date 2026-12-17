from datetime import UTC, datetime

import pytest
from bson import ObjectId
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError, WriteError

from squaredle_perf.migrations import MIGRATIONS, migrate
from squaredle_perf.store import Doc

SHA = "a" * 40


def result(**overrides: object) -> Doc:
    doc: Doc = {
        "key": "load_and_solve/sparse/5x5",
        "metric": "time",
        "unit": "ms",
        "value": 2.99,
        "harness_version": 1,
        "board_hash": "abc123",
        "commit": SHA,
        "machine": "laptop",
        "run": ObjectId(),
    }
    doc.update(overrides)
    return doc


def test_versions_are_unique_and_ascending() -> None:
    versions = [m.version for m in MIGRATIONS]
    assert versions == sorted(set(versions))


def test_migrate_creates_the_collections(db: Database[Doc]) -> None:
    assert migrate(db) == [1, 2]
    names = set(db.list_collection_names())
    assert {"commits", "machines", "runs", "results", "schema_migrations"} <= names


def test_migrate_twice_changes_nothing(db: Database[Doc]) -> None:
    migrate(db)
    assert migrate(db) == []
    assert db["schema_migrations"].count_documents({}) == len(MIGRATIONS)


def test_the_same_result_cannot_be_stored_twice(db: Database[Doc]) -> None:
    migrate(db)
    db["results"].insert_one(result())
    with pytest.raises(DuplicateKeyError):
        db["results"].insert_one(result())


def test_a_new_commit_is_a_new_result(db: Database[Doc]) -> None:
    migrate(db)
    db["results"].insert_one(result())
    db["results"].insert_one(result(commit="b" * 40))
    assert db["results"].count_documents({}) == 2


def test_a_result_without_a_value_is_rejected(db: Database[Doc]) -> None:
    migrate(db)
    bad = result()
    del bad["value"]
    with pytest.raises(WriteError):
        db["results"].insert_one(bad)


def test_a_commit_must_be_a_full_sha(db: Database[Doc]) -> None:
    migrate(db)
    with pytest.raises(WriteError):
        db["results"].insert_one(result(commit="abc123"))


def test_a_run_is_unique_per_commit_machine_and_start(db: Database[Doc]) -> None:
    migrate(db)
    run: Doc = {
        "commit": SHA,
        "machine": "laptop",
        "started_at": datetime(2026, 1, 1, tzinfo=UTC),
        "harness_version": 1,
    }
    db["runs"].insert_one(dict(run))
    with pytest.raises(DuplicateKeyError):
        db["runs"].insert_one(dict(run))
