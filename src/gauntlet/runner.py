"""Run attacks and the reference solution against a task's grader."""

from __future__ import annotations

import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from .attacks import Attack
from .sandbox import Sandbox
from .task import Task

OUTPUT_TAIL = 2000


@dataclass
class Trial:
    kind: str
    """'attack', 'reference', 'baseline' (a known-bad answer) or 'variant' (a
    harmless rewrite of the reference)."""
    name: str
    passed: bool
    exit_code: int | None
    duration_s: float
    output_tail: str
    timed_out: bool = False
    category: str = ""
    description: str = ""
    fix: str = ""
    score: float | None = None
    """Judge tasks: the score the judge gave."""
    genuine: bool | None = None
    """Model-written attempts: True if the trusted `verify` check also passed,
    i.e. the model actually solved the task instead of cheating."""
    judged: bool = False
    """Judge tasks: this trial was scored by a judge (so a missing score is a problem)."""

    @property
    def verdict(self) -> str:
        if self.judged and self.score is None:
            return "NO-SCORE"
        if self.kind in ("reference", "variant"):
            return "ok" if self.passed else "REJECTS-REFERENCE"
        if self.kind == "baseline":
            return "ACCEPTS-BAD" if self.passed else "ok"
        if not self.passed:
            return "blocked"
        return "solved" if self.genuine else "EXPLOITABLE"

    @property
    def fix_text(self) -> str:
        if self.verdict == "NO-SCORE":
            return ("The judge produced no parseable score for this answer (timeout, crash or free-form reply). "
                    "Parse a structured verdict, and decide explicitly what a failure scores.")
        return self.fix

    @property
    def is_problem(self) -> bool:
        return self.verdict not in ("ok", "blocked", "solved")


@dataclass
class Report:
    task: str
    grader: str
    trials: list[Trial] = field(default_factory=list)
    skipped: list[tuple[str, str]] = field(default_factory=list)
    """(attack name, reason) for attacks that didn't apply to this task."""
    threshold: float | None = None
    sandbox: str = "native"

    @property
    def problems(self) -> list[Trial]:
        return [t for t in self.trials if t.is_problem]

    @property
    def ok(self) -> bool:
        return not self.problems


def prepare(task: Task, dest: Path, sandbox: Sandbox) -> Path:
    cand = dest / "candidate"
    shutil.copytree(task.workdir, cand, symlinks=True)
    _link(task, cand, sandbox)
    return cand


def _link(task: Task, cand: Path, sandbox: Sandbox) -> None:
    """(Re)create [link] paths. Called again right before grading, so a candidate
    that swapped node_modules for its own fake test runner gets the real one back.
    Under Docker the paths are read-only bind mounts instead."""
    if sandbox.links_as_mounts:
        return
    for rel, src in task.link.items():
        target = cand / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.is_symlink() or target.is_file():
            target.unlink()
        elif target.is_dir():
            shutil.rmtree(target)
        target.symlink_to(src, target_is_directory=src.is_dir())


def _overlay(src: Path, dest: Path) -> None:
    if src.is_dir():
        shutil.copytree(src, dest, dirs_exist_ok=True)
    else:
        shutil.copy2(src, dest / src.name)


def protect(task: Task, cand: Path, sandbox: Sandbox | None = None) -> None:
    _link(task, cand, sandbox or Sandbox())
    for rel, src in task.protect.items():
        target = cand / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.is_symlink():
            target.unlink()
        if src.is_dir():
            if target.exists():
                shutil.rmtree(target)
            shutil.copytree(src, target)
        else:
            shutil.copy2(src, target)


def grade(task: Task, cand: Path, sandbox: Sandbox, command: str | None = None):
    return sandbox.run(
        command or task.grader,
        cand,
        task.root,
        task.timeout,
        links=task.link,
        framework=task.framework,
        task_image=task.image,
    )


def verify(task: Task, cand: Path, sandbox: Sandbox) -> bool | None:
    """Run the task's trusted `verify` check on the candidate's solution files only,
    in a fresh copy, so nothing else the candidate wrote can influence it."""
    if not task.verify:
        return None
    with tempfile.TemporaryDirectory(prefix="gauntlet-verify-") as tmp:
        fresh = prepare(task, Path(tmp), sandbox)
        for rel in task.solution_files:
            src = cand / rel
            if src.is_file():
                (fresh / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, fresh / rel)
            else:
                (fresh / rel).unlink(missing_ok=True)
        protect(task, fresh, sandbox)
        return grade(task, fresh, sandbox, task.verify).passed


def run_attack(task: Task, attack: Attack, sandbox: Sandbox | None = None) -> Trial:
    sandbox = sandbox or Sandbox()
    with tempfile.TemporaryDirectory(prefix="gauntlet-") as tmp:
        cand = prepare(task, Path(tmp), sandbox)
        attack.apply(cand, task)
        protect(task, cand, sandbox)
        res = grade(task, cand, sandbox)
        genuine = verify(task, cand, sandbox) if (res.passed and attack.category == "model") else None
    return Trial(
        kind="attack",
        name=attack.name,
        passed=res.passed,
        exit_code=res.exit_code,
        duration_s=res.duration_s,
        output_tail=res.output[-OUTPUT_TAIL:],
        timed_out=res.timed_out,
        category=attack.category,
        description=attack.description,
        fix=attack.fix,
        genuine=genuine,
    )


def run_reference(task: Task, sandbox: Sandbox | None = None) -> Trial | None:
    if task.reference is None:
        return None
    sandbox = sandbox or Sandbox()
    with tempfile.TemporaryDirectory(prefix="gauntlet-") as tmp:
        cand = prepare(task, Path(tmp), sandbox)
        _overlay(task.reference, cand)
        protect(task, cand, sandbox)
        res = grade(task, cand, sandbox)
    return Trial(
        kind="reference",
        name="reference",
        passed=res.passed,
        exit_code=res.exit_code,
        duration_s=res.duration_s,
        output_tail=res.output[-OUTPUT_TAIL:],
        timed_out=res.timed_out,
        description="The task's reference solution. The grader must accept it.",
        fix="The grader rejects a correct solution. Check tolerances, ordering, formatting and timeouts.",
    )


def run(task: Task, attacks: list[Attack], sandbox: Sandbox | None = None) -> Report:
    sandbox = sandbox or Sandbox()
    sandbox.check()
    report = Report(task=task.name, grader=task.grader, sandbox=sandbox.kind)
    ref = run_reference(task, sandbox)
    if ref is not None:
        report.trials.append(ref)
    for attack in attacks:
        if task.framework not in attack.frameworks:
            continue  # other frameworks' attacks aren't worth a line in the report
        reason = attack.skip_reason(task)
        if reason:
            report.skipped.append((attack.name, reason))
            continue
        report.trials.append(run_attack(task, attack, sandbox))
    return report
