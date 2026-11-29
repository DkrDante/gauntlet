"""Command-line entry point: `gauntlet run <task>`."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__, attacks, report
from .runner import run
from .task import Task, TaskError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="gauntlet", description=__doc__)
    parser.add_argument("--version", action="version", version=f"gauntlet {__version__}")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_run = sub.add_parser("run", help="attack a task's grader and report what gets through")
    p_run.add_argument("task", help="task directory or task.toml")
    p_run.add_argument("--attack", action="append", dest="attacks", help="run only this attack (repeatable)")
    p_run.add_argument("--markdown", type=Path, help="write a Markdown report here")
    p_run.add_argument("--json", type=Path, help="write a JSON report here")

    sub.add_parser("attacks", help="list available attacks")

    args = parser.parse_args(argv)

    if args.cmd == "attacks":
        for a in attacks.ATTACKS:
            print(f"{a.name:<24} [{a.category}] {a.description}")
        return 0

    try:
        task = Task.load(args.task)
        selected = attacks.get(args.attacks)
    except (TaskError, KeyError) as e:
        print(f"gauntlet: {e}", file=sys.stderr)
        return 2

    result = run(task, selected)
    print(report.summary(result))
    if args.markdown:
        args.markdown.write_text(report.to_markdown(result))
    if args.json:
        args.json.write_text(report.to_json(result))
    # Non-zero exit makes it usable as a CI gate.
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
