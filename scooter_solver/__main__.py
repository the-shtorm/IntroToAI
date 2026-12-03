"""Read one case and write one complete benchmark v2 solution."""

import argparse
import json
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

from .model import CaseError, parse_case
from .planner import DEFAULT_IMPROVE_BUDGET, SearchFailed, StockShortage, solve


def _write_solution(output: Path, solution: dict) -> None:
    temporary = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=output.parent, delete=False
        ) as stream:
            temporary = Path(stream.name)
            json.dump(solution, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
        temporary.replace(output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("solve", help="build a complete solution for one case")
    command.add_argument("case", type=Path)
    command.add_argument("--output", type=Path, required=True)
    command.add_argument(
        "--improve-budget", type=int, default=DEFAULT_IMPROVE_BUDGET,
        help="maximum distance-improvement attempts (default: %(default)s, 0 for greedy only)",
    )
    args = parser.parse_args(argv)
    if args.improve_budget < 0:
        parser.error("--improve-budget must be nonnegative")

    try:
        if args.case.resolve() == args.output.resolve():
            raise CaseError("case and output must be different files")
        case = parse_case(json.loads(args.case.read_text(encoding="utf-8")))
    except (ValueError, OSError) as error:
        print(f"Invalid input: {error}", file=sys.stderr)
        return 2

    try:
        solution = solve(case, improve_budget=args.improve_budget)
    except StockShortage as error:
        print(f"Insufficient stock: {error}", file=sys.stderr)
        return 3
    except SearchFailed as error:
        print(f"Search failed: {error}", file=sys.stderr)
        return 4

    try:
        _write_solution(args.output, solution)
    except OSError as error:
        print(f"Cannot write solution: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
