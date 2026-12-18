import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from squaredle_perf.bench import BenchError, run_suite
from squaredle_perf.config import get_config
from squaredle_perf.export import DEFAULT_OUT, ExportError, export
from squaredle_perf.ingest import IngestError, ingest, load_envelope
from squaredle_perf.migrations import migrate
from squaredle_perf.store import Store


def repetitions(value: str) -> int:
    number = int(value)
    if number < 3:
        raise argparse.ArgumentTypeError("needs at least 3 for a median")
    return number


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="squaredle-perf", description="Squaredle benchmark history"
    )
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("migrate", help="create or update collections and indexes")

    bench = commands.add_parser(
        "bench", help="run the solver's benchmark suite at one commit"
    )
    bench.add_argument(
        "--rev", default="HEAD", help="commit, branch or tag in the solver repo"
    )
    bench.add_argument("--repetitions", type=repetitions, default=5)
    bench.add_argument(
        "--runs", type=int, default=5, help="times to run the suite; the median is kept"
    )
    bench.add_argument("--filter", help="Google Benchmark filter, anchored with ^")
    pinning = bench.add_mutually_exclusive_group()
    pinning.add_argument("--cpu", type=int, help="pin to this CPU (default BENCH_CPU)")
    pinning.add_argument("--no-pin", action="store_true", help="do not pin the run")
    bench.add_argument(
        "--out", type=Path, help="output file (default out/bench-<sha12>.json)"
    )

    store = commands.add_parser("ingest", help="store bench files in MongoDB")
    store.add_argument("files", nargs="+", type=Path, help="files from `bench`")

    series = commands.add_parser("export", help="write the site data from MongoDB")
    series.add_argument("--machine", help="machine to chart (needed if several)")
    series.add_argument("--out", type=Path, default=DEFAULT_OUT, help="output file")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "migrate":
            with Store.from_config(get_config()) as store:
                applied = migrate(store.db)
            if applied:
                print("applied: " + ", ".join(str(v) for v in applied))
            else:
                print("up to date")
            return 0
        if args.command == "bench":
            config = get_config()
            cpu = None if args.no_pin else (args.cpu or config.BENCH_CPU)
            written = run_suite(
                repo=config.SOLVER_REPO,
                worktree=config.WORKTREE_DIR,
                rev=args.rev,
                wordlist_dir=config.wordlist_dir(),
                repetitions=args.repetitions,
                runs=args.runs,
                filter=args.filter,
                cpu=cpu,
                out=args.out,
            )
            print(f"wrote {written}")
            return 0
        if args.command == "ingest":
            envelopes = [load_envelope(path) for path in args.files]
            with Store.from_config(get_config()) as store:
                for envelope in envelopes:
                    s = ingest(store.db, envelope)
                    print(
                        f"{s.sha[:12]} new {s.new} "
                        f"updated {s.updated} unchanged {s.unchanged}"
                    )
            return 0
        if args.command == "export":
            with Store.from_config(get_config()) as store:
                data = export(store.db, args.machine, args.out)
            points = sum(len(s["points"]) for s in data["series"].values())
            print(f"wrote {args.out}: {len(data['series'])} series, {points} points")
            return 0
    except (ValueError, BenchError, IngestError, ExportError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 1
