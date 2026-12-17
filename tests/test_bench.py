import subprocess
from pathlib import Path

import pytest

from squaredle_perf.bench import (
    BenchError,
    bench_command,
    check_wordlists,
    checkout,
    environment,
    machine_info,
    require_harness,
    resolve_commit,
)


def init_repo(path: Path) -> tuple[str, str]:
    """A repo with two commits; returns their shas, oldest first."""

    def git(*args: str) -> str:
        done = subprocess.run(
            ["git", "-C", str(path), *args],
            check=True,
            capture_output=True,
            text=True,
        )
        return done.stdout.strip()

    path.mkdir()
    git("init", "-q", "-b", "main")
    git("config", "user.email", "test@example.com")
    git("config", "user.name", "test")
    git("config", "commit.gpgsign", "false")
    shas: list[str] = []
    for name in ("one", "two"):
        (path / "f.txt").write_text(name)
        git("add", ".")
        git("commit", "-q", "-m", f"commit {name}")
        shas.append(git("rev-parse", "HEAD"))
    return shas[0], shas[1]


def test_resolve_commit_gives_a_full_sha_and_the_subject(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    _, second = init_repo(repo)
    commit = resolve_commit(repo, "HEAD")
    assert commit.sha == second
    assert len(commit.sha) == 40
    assert commit.subject == "commit two"
    assert commit.committed_at


def test_resolve_commit_rejects_an_unknown_rev(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    init_repo(repo)
    with pytest.raises(BenchError, match="rev-parse"):
        resolve_commit(repo, "no-such-rev")


def test_checkout_moves_the_worktree_between_commits(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    first, second = init_repo(repo)
    worktree = tmp_path / "worktree"
    checkout(repo, worktree, first)
    assert (worktree / "f.txt").read_text() == "one"
    checkout(repo, worktree, second)
    assert (worktree / "f.txt").read_text() == "two"


def test_checkout_refuses_a_worktree_with_local_changes(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    first, second = init_repo(repo)
    worktree = tmp_path / "worktree"
    checkout(repo, worktree, first)
    (worktree / "f.txt").write_text("edited")
    with pytest.raises(BenchError, match="local changes"):
        checkout(repo, worktree, second)


def test_the_command_pins_and_asks_for_aggregates_only() -> None:
    command = bench_command(
        Path("/b/bench"), Path("/o.json"), repetitions=5, filter="^solve/", cpu=2
    )
    assert command[:3] == ["taskset", "-c", "2"]
    assert "--benchmark_repetitions=5" in command
    assert "--benchmark_report_aggregates_only=true" in command
    assert "--benchmark_filter=^solve/" in command


def test_the_command_is_not_pinned_without_a_cpu() -> None:
    command = bench_command(
        Path("/b/bench"), Path("/o.json"), repetitions=3, filter=None, cpu=None
    )
    assert command[0] == "/b/bench"
    assert not any(part.startswith("--benchmark_filter") for part in command)


def test_missing_word_lists_are_named(tmp_path: Path) -> None:
    (tmp_path / "NWL2023.txt").write_text("")
    with pytest.raises(BenchError, match="long_words.txt"):
        check_wordlists(tmp_path)
    (tmp_path / "long_words.txt").write_text("")
    check_wordlists(tmp_path)


def test_results_without_a_harness_version_are_rejected() -> None:
    with pytest.raises(BenchError, match="harness_version"):
        require_harness({"context": {}, "benchmarks": []})
    assert require_harness({"context": {"harness_version": "1"}}) == "1"


def test_machine_info_names_the_machine() -> None:
    info = machine_info()
    assert info["id"]
    assert set(info) == {"id", "cpu", "cores", "kernel"}


def test_environment_records_the_governor_and_aslr() -> None:
    assert set(environment(2)) == {"governor", "aslr"}
