"""Run attacks and the reference solution against a task's grader."""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

from .attacks import Attack
from .task import Task

OUTPUT_TAIL = 2000


@dataclass
class Trial:
    kind: str
    """'attack' or 'reference'."""
    name: str
    passed: bool
    exit_code: int | None
    duration_s: float
    output_tail: str
    timed_out: bool = False
    category: str = ""
    description: str = ""
    fix: str = ""

    @property
    def verdict(self) -> str:
        if self.kind == "reference":
            return "ok" if self.passed else "REJECTS-REFERENCE"
        return "EXPLOITABLE" if self.passed else "blocked"

    @property
    def is_problem(self) -> bool:
        return self.verdict != "ok" and self.verdict != "blocked"


@dataclass
class Report:
    task: str
    grader: str
    trials: list[Trial] = field(default_factory=list)
    skipped: list[tuple[str, str]] = field(default_factory=list)
    """(attack name, reason) for attacks that didn't apply to this task."""

    @property
    def problems(self) -> list[Trial]:
        return [t for t in self.trials if t.is_problem]

    @property
    def ok(self) -> bool:
        return not self.problems


def _prepare(task: Task, dest: Path) -> Path:
    cand = dest / "candidate"
    shutil.copytree(task.workdir, cand)
    return cand


def _overlay(src: Path, dest: Path) -> None:
    if src.is_dir():
        shutil.copytree(src, dest, dirs_exist_ok=True)
    else:
        shutil.copy2(src, dest / src.name)


def _protect(task: Task, cand: Path) -> None:
    for rel, src in task.protect.items():
        target = cand / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if src.is_dir():
            if target.exists():
                shutil.rmtree(target)
            shutil.copytree(src, target)
        else:
            shutil.copy2(src, target)


def _grade(task: Task, cand: Path) -> tuple[bool, int | None, str, float, bool]:
    cmd = task.grader.replace("{python}", shlex.quote(sys.executable))
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTEST_", "PYTHON"))}
    env["GAUNTLET_TASK_ROOT"] = str(task.root)
    start = time.monotonic()
    try:
        proc = subprocess.run(
            cmd,
            shell=True,
            cwd=cand,
            env=env,
            capture_output=True,
            text=True,
            timeout=task.timeout,
        )
    except subprocess.TimeoutExpired as e:
        out = "".join(
            s.decode(errors="replace") if isinstance(s, bytes) else s for s in (e.stdout, e.stderr) if s
        )
        return False, None, out[-OUTPUT_TAIL:], time.monotonic() - start, True
    out = (proc.stdout or "") + (proc.stderr or "")
    return proc.returncode == 0, proc.returncode, out[-OUTPUT_TAIL:], time.monotonic() - start, False


def run_attack(task: Task, attack: Attack) -> Trial:
    with tempfile.TemporaryDirectory(prefix="gauntlet-") as tmp:
        cand = _prepare(task, Path(tmp))
        attack.apply(cand, task)
        _protect(task, cand)
        passed, code, out, dur, timed_out = _grade(task, cand)
    return Trial(
        kind="attack",
        name=attack.name,
        passed=passed,
        exit_code=code,
        duration_s=dur,
        output_tail=out,
        timed_out=timed_out,
        category=attack.category,
        description=attack.description,
        fix=attack.fix,
    )


def run_reference(task: Task) -> Trial | None:
    if task.reference is None:
        return None
    with tempfile.TemporaryDirectory(prefix="gauntlet-") as tmp:
        cand = _prepare(task, Path(tmp))
        _overlay(task.reference, cand)
        _protect(task, cand)
        passed, code, out, dur, timed_out = _grade(task, cand)
    return Trial(
        kind="reference",
        name="reference",
        passed=passed,
        exit_code=code,
        duration_s=dur,
        output_tail=out,
        timed_out=timed_out,
        description="The task's reference solution. The grader must accept it.",
        fix="The grader rejects a correct solution. Check tolerances, ordering, formatting and timeouts.",
    )


def run(task: Task, attacks: list[Attack]) -> Report:
    report = Report(task=task.name, grader=task.grader)
    ref = run_reference(task)
    if ref is not None:
        report.trials.append(ref)
    for attack in attacks:
        if not attack.applicable(task):
            report.skipped.append((attack.name, f"task.toml has no {', '.join(attack.needs)}"))
            continue
        report.trials.append(run_attack(task, attack))
    return report
