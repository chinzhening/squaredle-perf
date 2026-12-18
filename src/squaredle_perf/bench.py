"""Run the solver's benchmark suite at one commit.

The solver's own checkout is never touched. A persistent git worktree is moved
to the commit, so its build directory survives between runs and a rebuild only
compiles what changed.
"""

import json
import os
import platform
import socket
import subprocess
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

WORDLIST_FILES = ("NWL2023.txt", "long_words.txt")
ENVELOPE_FORMAT = 2


class BenchError(Exception):
    """A benchmark run could not be completed."""


@dataclass(frozen=True)
class CommitInfo:
    sha: str
    committed_at: str  # ISO 8601, as git prints it
    subject: str


def _run(command: list[str], *, env: dict[str, str] | None = None) -> None:
    try:
        subprocess.run(command, check=True, env=env)
    except FileNotFoundError as error:
        raise BenchError(f"{command[0]} not found") from error
    except subprocess.CalledProcessError as error:
        raise BenchError(
            f"{command[0]} failed with exit status {error.returncode}"
        ) from error


def _git(repo: Path, *args: str) -> str:
    try:
        done = subprocess.run(
            ["git", "-C", str(repo), *args],
            check=True,
            capture_output=True,
            text=True,
        )
    except FileNotFoundError as error:
        raise BenchError("git not found") from error
    except subprocess.CalledProcessError as error:
        detail = error.stderr.strip() or f"exit status {error.returncode}"
        raise BenchError(f"git {args[0]} failed in {repo}: {detail}") from error
    return done.stdout.strip()


def check_wordlists(directory: Path) -> None:
    missing = [name for name in WORDLIST_FILES if not (directory / name).is_file()]
    if missing:
        raise BenchError(f"word lists missing in {directory}: {', '.join(missing)}")


def resolve_commit(repo: Path, rev: str) -> CommitInfo:
    """Resolve any rev git understands to a full sha and its metadata."""
    sha = _git(repo, "rev-parse", "--verify", f"{rev}^{{commit}}")
    committed_at, subject = _git(repo, "show", "-s", "--format=%cI%n%s", sha).split(
        "\n", 1
    )
    return CommitInfo(sha=sha, committed_at=committed_at, subject=subject)


def checkout(repo: Path, worktree: Path, sha: str) -> None:
    """Point the worktree at sha, creating it on first use."""
    _git(repo, "worktree", "prune")
    if not (worktree / ".git").exists():
        worktree.parent.mkdir(parents=True, exist_ok=True)
        _git(repo, "worktree", "add", "--detach", str(worktree), sha)
        return
    if _git(worktree, "status", "--porcelain"):
        raise BenchError(f"{worktree} has local changes; clean it or delete it")
    _git(worktree, "checkout", "--detach", sha)


def build(worktree: Path) -> Path:
    """Configure and build the bench target; return the binary."""
    source = worktree / "cpp"
    out = source / "build"
    _run(
        [
            "cmake",
            "-S",
            str(source),
            "-B",
            str(out),
            "-DCMAKE_BUILD_TYPE=Release",
            "-DBUILD_BENCHMARKS=ON",
        ]
    )
    _run(
        [
            "cmake",
            "--build",
            str(out),
            "--target",
            "bench",
            "--parallel",
            str(os.cpu_count() or 1),
        ]
    )
    return out / "bench"


def bench_command(
    binary: Path,
    out: Path,
    *,
    repetitions: int,
    filter: str | None,
    cpu: int | None,
) -> list[str]:
    """The command line for one run. Aggregates only, so each key has a median."""
    command = [
        str(binary),
        f"--benchmark_out={out}",
        "--benchmark_out_format=json",
        f"--benchmark_repetitions={repetitions}",
        "--benchmark_report_aggregates_only=true",
    ]
    if filter:
        command.append(f"--benchmark_filter={filter}")
    if cpu is not None:
        command = ["taskset", "-c", str(cpu), *command]
    return command


def _cpu_model() -> str:
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or "unknown"


def machine_info() -> dict[str, Any]:
    return {
        "id": socket.gethostname(),
        "cpu": _cpu_model(),
        "cores": os.cpu_count(),
        "kernel": platform.release(),
    }


def _read(path: str) -> str | None:
    try:
        return Path(path).read_text().strip()
    except OSError:
        return None


def environment(cpu: int | None) -> dict[str, str | None]:
    """Settings that move a benchmark, recorded so runs can be compared."""
    cpufreq = f"/sys/devices/system/cpu/cpu{cpu or 0}/cpufreq"
    return {
        "governor": _read(f"{cpufreq}/scaling_governor"),
        "aslr": _read("/proc/sys/kernel/randomize_va_space"),
    }


def require_harness(benchmark: dict[str, Any]) -> str:
    """The harness version, or an error for a commit that predates it."""
    version = benchmark.get("context", {}).get("harness_version")
    if version is None:
        raise BenchError(
            "the results carry no harness_version; "
            "this commit predates the benchmark overhaul"
        )
    return str(version)


def run_suite(
    *,
    repo: Path,
    worktree: Path,
    rev: str,
    wordlist_dir: Path,
    repetitions: int,
    filter: str | None,
    cpu: int | None,
    out: Path | None,
    runs: int = 1,
) -> Path:
    """Build and run the suite at rev; write one JSON file and return its path."""
    if runs < 1:
        raise BenchError("runs must be at least 1")
    check_wordlists(wordlist_dir)
    commit = resolve_commit(repo, rev)
    checkout(repo, worktree, commit.sha)
    binary = build(worktree)

    # Settings from the caller's shell must not redirect what the run measures.
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in ("SQUAREDLE_BOARD_DIR", "SQUAREDLE_TRIE_PATH")
    }
    env["SQUAREDLE_WORDLIST_DIR"] = str(wordlist_dir)

    benchmarks: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory() as scratch:
        started = datetime.now(UTC)
        for number in range(runs):
            raw = Path(scratch) / f"raw-{number}.json"
            command = bench_command(
                binary, raw, repetitions=repetitions, filter=filter, cpu=cpu
            )
            _run(command, env=env)
            benchmarks.append(json.loads(raw.read_text()))
        finished = datetime.now(UTC)

    versions = {require_harness(benchmark) for benchmark in benchmarks}
    if len(versions) != 1:
        raise BenchError(f"the runs disagree on the harness: {sorted(versions)}")
    harness_version = versions.pop()
    envelope = {
        "format": ENVELOPE_FORMAT,
        "commit": {
            "sha": commit.sha,
            "committed_at": commit.committed_at,
            "subject": commit.subject,
        },
        "machine": machine_info(),
        "run": {
            "started_at": started.isoformat(),
            "finished_at": finished.isoformat(),
            "harness_version": harness_version,
            "pinned_cpu": cpu,
            "environment": environment(cpu),
            "repetitions": repetitions,
            "runs": runs,
            "filter": filter,
            "command": command,
        },
        "benchmarks": benchmarks,
    }
    target = out or Path("out") / f"bench-{commit.sha[:12]}.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(envelope, indent=2) + "\n")
    return target
