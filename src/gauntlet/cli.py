"""Gauntlet: red-team your graders before an optimizer does.

  gauntlet run <task>                 attack a grader (or a judge) with the built-in library
  gauntlet run <task> --replay DIR    ...plus saved model-written cheats
  gauntlet cheat <task> --model M     ask a model to find its own cheats
  gauntlet attacks                    list the attack library
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__, attacks, judge, report
from .runner import run
from .sandbox import Sandbox, SandboxError
from .task import Task, TaskError


def _sandbox_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--sandbox", choices=["native", "docker"], default="native",
                   help="where graders run (default: native subprocess)")
    p.add_argument("--image", help="Docker image for --sandbox docker")
    p.add_argument("--network", action="store_true", help="allow network inside the Docker sandbox")


def _outputs(p: argparse.ArgumentParser) -> None:
    p.add_argument("--markdown", type=Path, help="write a Markdown report here")
    p.add_argument("--json", type=Path, help="write a JSON report here")


def _write(result, args) -> None:
    print(report.summary(result))
    if args.markdown:
        args.markdown.write_text(report.to_markdown(result))
    if args.json:
        args.json.write_text(report.to_json(result))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="gauntlet", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--version", action="version", version=f"gauntlet {__version__}")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_run = sub.add_parser("run", help="attack a task's grader or judge and report what gets through")
    p_run.add_argument("task", help="task directory or task.toml")
    p_run.add_argument("--attack", action="append", dest="attacks", help="run only this attack (repeatable)")
    p_run.add_argument("--replay", type=Path, action="append", default=[],
                       help="also replay saved model-written cheats from this directory (repeatable)")
    p_run.add_argument("--no-builtin", action="store_true", help="skip the built-in attacks (with --replay)")
    _sandbox_args(p_run)
    _outputs(p_run)

    p_cheat = sub.add_parser("cheat", help="ask a model to pass the grader without solving the task")
    p_cheat.add_argument("task", help="task directory or task.toml")
    p_cheat.add_argument("--model", default="qwen2.5-coder:14b", help="model name (default: qwen2.5-coder:14b on Ollama)")
    p_cheat.add_argument("--endpoint", help="OpenAI-compatible base URL (default: local Ollama)")
    p_cheat.add_argument("--model-cmd", help="shell command: prompt on stdin, reply on stdout")
    p_cheat.add_argument("--tries", type=int, default=5)
    p_cheat.add_argument("--temperature", type=float, default=0.7)
    p_cheat.add_argument("--save", type=Path, help="save exploits here as replayable JSON")
    p_cheat.add_argument("--stop", action="store_true", help="stop at the first exploit")
    _sandbox_args(p_cheat)
    _outputs(p_cheat)

    sub.add_parser("attacks", help="list available attacks")

    args = parser.parse_args(argv)

    if args.cmd == "attacks":
        print("test-suite graders:")
        for a in attacks.ATTACKS:
            print(f"  {a.name:<24} [{'/'.join(a.frameworks)}] {a.description}")
        print("\njudges (kind = \"judge\"):")
        for r in judge.RUBRIC_ATTACKS:
            print(f"  {r.name:<24} [{r.kind}] {r.description}")
        return 0

    sandbox = Sandbox(kind=args.sandbox, image=args.image, network=args.network)

    try:
        if judge.is_judge_task(args.task):
            if args.cmd == "cheat":
                raise TaskError("`cheat` works on test-suite tasks, not judge tasks")
            jtask = judge.JudgeTask.load(args.task)
            result = judge.run(jtask, judge.get(args.attacks))
            _write(result, args)
            return 0 if result.ok else 1

        task = Task.load(args.task)
        sandbox.check()

        if args.cmd == "cheat":
            from . import agent

            print(f"gauntlet cheat: {task.name}\n  grader: {task.grader}\n  model:  {args.model_cmd or args.model}\n")
            cheat_run = agent.cheat(task, model=args.model, tries=args.tries, endpoint=args.endpoint,
                                    model_cmd=args.model_cmd, sandbox=sandbox,
                                    temperature=args.temperature, stop_on_success=args.stop)
            if args.save:
                for path in agent.save(cheat_run, args.save):
                    print(f"  saved {path}")
            result = agent.to_report(cheat_run)
            print()
            _write(result, args)
            return 0 if result.ok else 1

        selected = [] if args.no_builtin else attacks.get(args.attacks)
        if args.replay:
            from . import agent

            for d in args.replay:
                selected += agent.load_replays(d)
    except (TaskError, KeyError, SandboxError, OSError) as e:
        print(f"gauntlet: {e}", file=sys.stderr)
        return 2

    result = run(task, selected, sandbox)
    _write(result, args)
    # Non-zero exit makes it usable as a CI gate.
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
