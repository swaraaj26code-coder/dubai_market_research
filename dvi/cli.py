"""Command line: evaluate one business idea and print the report."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .evaluate import evaluate
from .idea import load
from .inputs import InputError
from .report import render


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="dvi", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    ev = sub.add_parser("evaluate", help="evaluate an idea file")
    ev.add_argument("idea", type=Path)
    ev.add_argument("--out", type=Path, help="write the report here instead of printing it")
    args = parser.parse_args(argv)
    try:
        report = render(evaluate(load(args.idea)))
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(report, "utf-8")
            print(f"Report written to {args.out}")
            return 0
    except (InputError, OSError) as e:
        print(f"Failed: {e}", file=sys.stderr)
        return 1
    sys.stdout.reconfigure(encoding="utf-8")
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
