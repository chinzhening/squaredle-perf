"""Numbered, idempotent schema migrations.

A migration runs once and is recorded in schema_migrations. Never edit one that
has run anywhere; add the next number. The document shapes live here.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from pymongo.database import Database

from squaredle_perf.store import Doc

SHA = r"^[0-9a-f]{40}$"
NUMBER = ["int", "long", "double"]
INTEGER = ["int", "long"]


def _schema(required: list[str], properties: Doc) -> Doc:
    return {
        "$jsonSchema": {
            "bsonType": "object",
            "required": required,
            "properties": properties,
        }
    }


def _ensure_collection(db: Database[Doc], name: str, validator: Doc) -> None:
    """Create a collection with its validator, unless it exists."""
    if name not in db.list_collection_names():
        db.create_collection(name, validator=validator)


def _m001(db: Database[Doc]) -> None:
    """The four collections, their validators and indexes."""
    _ensure_collection(
        db,
        "commits",
        _schema(
            ["committed_at", "subject"],
            {
                "_id": {"bsonType": "string", "pattern": SHA},
                "committed_at": {"bsonType": "date"},
                "subject": {"bsonType": "string"},
            },
        ),
    )
    _ensure_collection(
        db,
        "machines",
        _schema(
            ["first_seen"],
            {
                "_id": {"bsonType": "string", "minLength": 1},
                "first_seen": {"bsonType": "date"},
            },
        ),
    )
    _ensure_collection(
        db,
        "runs",
        _schema(
            ["commit", "machine", "started_at", "harness_version"],
            {
                "commit": {"bsonType": "string", "pattern": SHA},
                "machine": {"bsonType": "string", "minLength": 1},
                "started_at": {"bsonType": "date"},
                "harness_version": {"bsonType": INTEGER},
            },
        ),
    )
    _ensure_collection(
        db,
        "results",
        _schema(
            [
                "key",
                "metric",
                "unit",
                "value",
                "harness_version",
                "commit",
                "machine",
                "run",
            ],
            {
                "key": {"bsonType": "string", "minLength": 1},
                "metric": {"bsonType": "string", "minLength": 1},
                "unit": {"bsonType": "string", "minLength": 1},
                "value": {"bsonType": NUMBER},
                "harness_version": {"bsonType": INTEGER},
                "board_hash": {"bsonType": "string"},
                "commit": {"bsonType": "string", "pattern": SHA},
                "machine": {"bsonType": "string", "minLength": 1},
                "run": {"bsonType": "objectId"},
            },
        ),
    )

    db["commits"].create_index("committed_at", name="by_date")
    db["results"].create_index(
        [
            ("key", 1),
            ("metric", 1),
            ("harness_version", 1),
            ("board_hash", 1),
            ("commit", 1),
            ("machine", 1),
        ],
        unique=True,
        name="result_identity",
    )
    db["results"].create_index(
        [("key", 1), ("harness_version", 1), ("metric", 1)], name="by_key"
    )


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    apply: Callable[[Database[Doc]], None]


def _m002(db: Database[Doc]) -> None:
    """One run per commit, machine and start time, so ingest can repeat."""
    db["runs"].create_index(
        [("commit", 1), ("machine", 1), ("started_at", 1)],
        unique=True,
        name="run_identity",
    )


MIGRATIONS = [
    Migration(1, "collections, validators and indexes", _m001),
    Migration(2, "one run per commit, machine and start", _m002),
]


def migrate(db: Database[Doc]) -> list[int]:
    """Apply every migration not yet recorded; return the versions applied now."""
    done = {doc["_id"] for doc in db["schema_migrations"].find({}, {"_id": 1})}
    applied: list[int] = []
    for migration in MIGRATIONS:
        if migration.version in done:
            continue
        migration.apply(db)
        db["schema_migrations"].insert_one(
            {
                "_id": migration.version,
                "name": migration.name,
                "applied_at": datetime.now(UTC),
            }
        )
        applied.append(migration.version)
    return applied
