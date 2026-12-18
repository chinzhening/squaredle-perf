import copy

import pytest

from squaredle_perf.ingest import build_documents
from squaredle_perf.store import Doc
from tests.test_ingest import envelope, sparse_rows


def scaled(factor: float) -> Doc:
    """One run of the sample suite, with every median multiplied by factor."""
    run: Doc = copy.deepcopy(envelope(sparse_rows())["benchmark"])
    for row in run["benchmarks"]:
        if row["aggregate_name"] == "median":
            row["real_time"] *= factor
    return run


def test_runs_are_combined_by_median_with_a_spread() -> None:
    data = envelope(sparse_rows())
    del data["benchmark"]
    data["benchmarks"] = [scaled(1.0), scaled(1.1), scaled(0.9)]
    values = {doc["metric"]: doc["value"] for doc in build_documents(data).results}
    assert values["time"] == pytest.approx(2.72)
    assert values["time_spread"] == pytest.approx(0.2)
    assert values["time_cv"] == pytest.approx(0.0078)


def test_a_single_run_has_no_spread() -> None:
    metrics = {
        doc["metric"] for doc in build_documents(envelope(sparse_rows())).results
    }
    assert metrics == {"time", "time_cv"}
