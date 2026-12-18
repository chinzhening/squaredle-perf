"""Turn stored results into the static JSON the site reads."""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pymongo.database import Database

from squaredle_perf.store import Doc

FORMAT = 1
TIME_METRICS = {"time", "time_cv", "time_spread"}
DEFAULT_OUT = Path(__file__).resolve().parents[2] / "site/static/data/series.json"


class ExportError(Exception):
    """Raised when there is nothing sensible to export."""


def _iso(moment: datetime) -> str:
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment.astimezone(UTC).isoformat().replace("+00:00", "Z")


def pick_machine(db: Database[Doc], wanted: str | None) -> Doc:
    """The machine to chart. With one stored, no choice is needed."""
    machines = {m["_id"]: m for m in db["machines"].find({})}
    if not machines:
        raise ExportError("no machines stored, ingest a bench file first")
    if wanted is not None:
        if wanted not in machines:
            raise ExportError(f"unknown machine {wanted!r}")
        return machines[wanted]
    if len(machines) > 1:
        names = ", ".join(sorted(machines))
        raise ExportError(f"several machines stored, pick one with --machine: {names}")
    return next(iter(machines.values()))


def _rank(row: Doc, commits: dict[str, Doc]) -> tuple[int, datetime, str]:
    """Newer harness first, then newer commit: the larger, the more current."""
    committed = commits[row["commit"]]["committed_at"]
    return (row["harness_version"], committed, row["commit"])


def _counters(rows: list[Doc], commits: dict[str, Doc]) -> Doc:
    """The latest value of each counter among one key's rows."""
    best: dict[str, Doc] = {}
    for row in rows:
        metric = row["metric"]
        if metric in TIME_METRICS:
            continue
        if metric not in best or _rank(row, commits) > _rank(best[metric], commits):
            best[metric] = row
    return {
        metric: {"unit": row["unit"], "value": row["value"], "commit": row["commit"]}
        for metric, row in sorted(best.items())
    }


def _series(
    rows: list[Doc], commits: dict[str, Doc], runs: dict[Any, Doc]
) -> Doc | None:
    """One key's points, oldest commit first, all measured the same way."""
    timed = [r for r in rows if r["metric"] == "time"]
    if not timed:
        return None
    harness = max(r["harness_version"] for r in timed)
    timed = [r for r in timed if r["harness_version"] == harness]
    timed.sort(key=lambda r: (commits[r["commit"]]["committed_at"], r["commit"]))
    latest = timed[-1]
    board_hash = latest.get("board_hash")
    timed = [r for r in timed if r.get("board_hash") == board_hash]

    def by_commit(metric: str) -> dict[str, float]:
        return {
            r["commit"]: r["value"]
            for r in rows
            if r["metric"] == metric
            and r["harness_version"] == harness
            and r.get("board_hash") == board_hash
        }

    noise = by_commit("time_cv")
    spread = by_commit("time_spread")
    return {
        "what": latest["what"],
        "solver": latest.get("solver"),
        "board": latest.get("board"),
        "unit": latest["unit"],
        "harness_version": harness,
        "board_hash": board_hash,
        "points": [
            {
                "commit": r["commit"],
                "subject": commits[r["commit"]]["subject"],
                "date": _iso(commits[r["commit"]]["committed_at"]),
                "value": r["value"],
                "cv": noise.get(r["commit"]),
                "spread": spread.get(r["commit"]),
                "runs": runs.get(r.get("run"), {}).get("runs"),
                "repetitions": runs.get(r.get("run"), {}).get("repetitions"),
            }
            for r in timed
        ],
    }


def build_series(db: Database[Doc], machine: Doc) -> Doc:
    commits = {c["_id"]: c for c in db["commits"].find({})}
    runs = {r["_id"]: r for r in db["runs"].find({"machine": machine["_id"]})}
    by_key: dict[str, list[Doc]] = {}
    for row in db["results"].find({"machine": machine["_id"]}):
        by_key.setdefault(row["key"], []).append(row)
    series: Doc = {}
    counters: Doc = {}
    for key in sorted(by_key):
        one = _series(by_key[key], commits, runs)
        if one is not None:
            series[key] = one
        found = _counters(by_key[key], commits)
        if found:
            counters[key] = found
    return {
        "format": FORMAT,
        "generated_at": _iso(datetime.now(UTC)),
        "machine": {
            "id": machine["_id"],
            "cpu": machine["cpu"],
            "cores": machine["cores"],
            "kernel": machine["kernel"],
        },
        "series": series,
        "counters": counters,
    }


def export(db: Database[Doc], machine: str | None, out: Path) -> Doc:
    data = build_series(db, pick_machine(db, machine))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return data
