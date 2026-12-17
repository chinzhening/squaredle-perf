import argparse
import sys
from collections.abc import Sequence

from squaredle_perf.config import get_config
from squaredle_perf.migrations import migrate
from squaredle_perf.store import Store


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="squaredle-perf", description="Squaredle benchmark history"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("migrate", help="create or update collections and indexes")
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
    except ValueError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 1
