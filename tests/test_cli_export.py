from squaredle_perf.cli import build_parser
from squaredle_perf.export import DEFAULT_OUT


def test_export_defaults() -> None:
    args = build_parser().parse_args(["export"])
    assert args.out == DEFAULT_OUT
    assert args.machine is None
