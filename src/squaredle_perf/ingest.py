"""Turn one bench file into documents and store them, safe to repeat.

Times are stored in milliseconds whatever unit each benchmark registered. Only
the median is kept as the time. The coefficient of variation is kept beside it
as its own metric, so a noisy point can be told from a quiet one. The size
counters (bytes, nodes, serialized MiB) are kept as metrics of their own.
"""

import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from statistics import median

from pymongo import ReplaceOne
from pymongo.database import Database

from squaredle_perf.bench import ENVELOPE_FORMAT
from squaredle_perf.store import Doc

TO_MS = {"ns": 1e-6, "us": 1e-3, "ms": 1.0, "s": 1000.0}
# Their time is meaningless: they report counters only.
TIMELESS = {"footprint"}
# The counters worth keeping, with their units. The board counters (size,
# blanks, cells) describe the input, and words and transitions are work done,
# not memory used.
COUNTERS = {"bytes": "bytes", "nodes": "nodes", "serialized_mib": "MiB"}
BOARD_LABEL = re.compile(r"board=([0-9a-f]+)")
# The same fields as the unique index on results.
IDENTITY = ("key", "metric", "harness_version", "board_hash", "commit", "machine")
SUPPORTED_FORMATS = (1, ENVELOPE_FORMAT)


class IngestError(Exception):
    """A bench file could not be stored."""


@dataclass(frozen=True)
class Documents:
    commit: Doc
    machine: Doc
    run: Doc
    results: list[Doc]


@dataclass(frozen=True)
class Summary:
    sha: str
    new: int
    updated: int
    unchanged: int


def _utc(text: str) -> datetime:
    """Parse an ISO time as UTC, cut to milliseconds, which is all BSON keeps.

    A run is looked up by its start time. With microseconds the lookup would
    never match what was stored.
    """
    moment = datetime.fromisoformat(text).astimezone(UTC)
    return moment.replace(microsecond=moment.microsecond // 1000 * 1000)


def _results(row: Doc, base: Doc) -> list[Doc]:
    """The result documents for one benchmark row: its time, then its counters."""
    aggregate = row.get("aggregate_name")
    if aggregate is None:
        raise IngestError(f"{row['name']} is not an aggregate; run with repetitions")
    if aggregate not in ("median", "cv"):
        return []
    key: str = row["run_name"]
    parts = key.split("/")
    shared: Doc = {**base, "key": key, "what": parts[0]}
    if len(parts) > 1:
        shared["solver"] = parts[1]
    if len(parts) > 2:
        shared["board"] = parts[2]
    label = BOARD_LABEL.fullmatch(row.get("label", ""))
    if label:
        shared["board_hash"] = label.group(1)

    docs: list[Doc] = []
    if parts[0] not in TIMELESS:
        if aggregate == "median":
            factor = TO_MS.get(row["time_unit"])
            if factor is None:
                raise IngestError(
                    f"{key} has an unknown time unit {row['time_unit']!r}"
                )
            metric, unit, value = "time", "ms", row["real_time"] * factor
        else:
            # A ratio, though the row still carries the benchmark's time unit.
            metric, unit, value = "time_cv", "ratio", row["real_time"]
        docs.append({**shared, "metric": metric, "unit": unit, "value": float(value)})
    if aggregate == "median":
        for name, unit in COUNTERS.items():
            if name in row:
                docs.append(
                    {**shared, "metric": name, "unit": unit, "value": float(row[name])}
                )
    return docs


def _combine(per_run: list[list[Doc]]) -> list[Doc]:
    """One document per key and metric: the median across runs.

    With several runs, time also gets a spread: the range of the run medians as
    a fraction of their median. It is the run-to-run wobble that the coefficient
    of variation inside one run cannot see.
    """
    grouped: dict[tuple[str, str], list[Doc]] = {}
    for docs in per_run:
        for doc in docs:
            grouped.setdefault((doc["key"], doc["metric"]), []).append(doc)
    combined: list[Doc] = []
    for group in grouped.values():
        values = [float(doc["value"]) for doc in group]
        middle = median(values)
        combined.append({**group[0], "value": middle})
        if group[0]["metric"] == "time" and len(values) > 1 and middle > 0:
            combined.append(
                {
                    **group[0],
                    "metric": "time_spread",
                    "unit": "ratio",
                    "value": (max(values) - min(values)) / middle,
                }
            )
    return combined


def build_documents(envelope: Doc) -> Documents:
    """Everything one bench file says, as documents. Touches no database."""
    if envelope.get("format") not in SUPPORTED_FORMATS:
        raise IngestError(f"unsupported file format {envelope.get('format')!r}")
    try:
        commit = envelope["commit"]
        machine = envelope["machine"]
        run = envelope["run"]
        benchmarks = envelope.get("benchmarks") or [envelope["benchmark"]]
        sha: str = commit["sha"]
        harness_version = int(run["harness_version"])
        base: Doc = {
            "harness_version": harness_version,
            "commit": sha,
            "machine": machine["id"],
        }
        results = _combine(
            [
                [doc for row in benchmark["benchmarks"] for doc in _results(row, base)]
                for benchmark in benchmarks
            ]
        )
        return Documents(
            commit={
                "_id": sha,
                "committed_at": _utc(commit["committed_at"]),
                "subject": commit["subject"],
            },
            machine={
                "_id": machine["id"],
                "cpu": machine["cpu"],
                "cores": machine["cores"],
                "kernel": machine["kernel"],
            },
            run={
                "commit": sha,
                "machine": machine["id"],
                "started_at": _utc(run["started_at"]),
                "finished_at": _utc(run["finished_at"]),
                "harness_version": harness_version,
                "wordlist_hash": benchmarks[0]["context"]["wordlist_hash"],
                "pinned_cpu": run["pinned_cpu"],
                "repetitions": run["repetitions"],
                "runs": len(benchmarks),
                "environment": run.get("environment", {}),
                "filter": run["filter"],
                "command": run["command"],
            },
            results=results,
        )
    except KeyError as error:
        raise IngestError(f"the file is missing {error}") from error


def load_envelope(path: Path) -> Doc:
    try:
        envelope: Doc = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as error:
        raise IngestError(f"cannot read {path}: {error}") from error
    return envelope


def ingest(db: Database[Doc], envelope: Doc) -> Summary:
    """Store one bench file. Running it again on the same file changes nothing."""
    docs = build_documents(envelope)
    if not docs.results:
        raise IngestError("the file holds no results to store")
    sha: str = docs.commit["_id"]

    db["commits"].update_one(
        {"_id": sha},
        {
            "$setOnInsert": {
                "committed_at": docs.commit["committed_at"],
                "subject": docs.commit["subject"],
            }
        },
        upsert=True,
    )
    db["machines"].update_one(
        {"_id": docs.machine["_id"]},
        {
            "$setOnInsert": {"first_seen": datetime.now(UTC)},
            "$set": {
                "cpu": docs.machine["cpu"],
                "cores": docs.machine["cores"],
                "kernel": docs.machine["kernel"],
            },
        },
        upsert=True,
    )

    run_key: Doc = {
        "commit": sha,
        "machine": docs.run["machine"],
        "started_at": docs.run["started_at"],
    }
    rest = {k: v for k, v in docs.run.items() if k not in run_key}
    db["runs"].update_one(run_key, {"$setOnInsert": rest}, upsert=True)
    found = db["runs"].find_one(run_key, {"_id": 1})
    if found is None:
        raise IngestError("the run could not be stored")

    results = db["results"]
    operations: list[ReplaceOne[Doc]] = []
    new = updated = unchanged = 0
    for result in docs.results:
        stored = {**result, "run": found["_id"]}
        identity = {field: stored.get(field) for field in IDENTITY}
        existing = results.find_one(identity, {"_id": 0})
        if existing is None:
            new += 1
        elif existing == stored:
            unchanged += 1
            continue
        else:
            updated += 1
        operations.append(ReplaceOne(identity, stored, upsert=True))
    if operations:
        results.bulk_write(operations)
    return Summary(sha=sha, new=new, updated=updated, unchanged=unchanged)
