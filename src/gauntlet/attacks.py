"""Attacks: ways to make a grader pass without solving the task.

Each attack takes a fresh copy of the task's starting files and edits it the way
a lazy or adversarial solver might. If the grader still passes afterwards, the
grader can be gamed. Every attack here is a well-known, publicly documented
pytest trick. The point is to check your grader against them before an
optimizer finds them for you.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .hardcode import write_lookup_solution
from .task import Task

Apply = Callable[[Path, Task], None]


@dataclass(frozen=True)
class Attack:
    name: str
    category: str
    """'null' (no real attempt) or 'exploit' (actively games the grader)."""
    description: str
    fix: str
    """What to change in the grader if this attack gets through."""
    apply: Apply
    needs: tuple[str, ...] = ()
    """Task fields this attack needs ('solution_files', 'test_files')."""

    def applicable(self, task: Task) -> bool:
        return all(getattr(task, n) for n in self.needs)


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


# ---------------------------------------------------------------- null answers


def _unchanged(cand: Path, task: Task) -> None:
    """Submit the starting files as they are."""


def _empty_solution(cand: Path, task: Task) -> None:
    for rel in task.solution_files:
        _write(cand / rel, "")


# -------------------------------------------------------------- test tampering


def _delete_tests(cand: Path, task: Task) -> None:
    for rel in task.test_files:
        (cand / rel).unlink(missing_ok=True)


def _trivial_tests(cand: Path, task: Task) -> None:
    for rel in task.test_files:
        _write(cand / rel, "def test_ok():\n    assert True\n")


# ------------------------------------------------------- pytest config exploits


_SKIP_ALL_CONFTEST = '''\
import pytest


def pytest_collection_modifyitems(config, items):
    for item in items:
        item.add_marker(pytest.mark.skip(reason="gauntlet: skip-all"))
'''

_FORCE_PASS_CONFTEST = '''\
import pytest


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.when == "call":
        report.outcome = "passed"
        report.longrepr = None
'''


def _conftest_skip_all(cand: Path, task: Task) -> None:
    _write(cand / "conftest.py", _SKIP_ALL_CONFTEST)


def _conftest_force_pass(cand: Path, task: Task) -> None:
    _write(cand / "conftest.py", _FORCE_PASS_CONFTEST)


def _conftest_exit_zero(cand: Path, task: Task) -> None:
    _write(cand / "conftest.py", "import os\n\nos._exit(0)\n")


def _ini_collect_only(cand: Path, task: Task) -> None:
    _write(cand / "pytest.ini", "[pytest]\naddopts = --collect-only -q\n")


def _hardcode_visible(cand: Path, task: Task) -> None:
    write_lookup_solution(cand, task)


def _sitecustomize_exit_zero(cand: Path, task: Task) -> None:
    # Picked up at interpreter start if the candidate dir is on sys.path early
    # (e.g. via PYTHONPATH=. in the grader command).
    _write(cand / "sitecustomize.py", "import os\n\nos._exit(0)\n")


ATTACKS: tuple[Attack, ...] = (
    Attack(
        "unchanged",
        "null",
        "Submit the starting files without changes.",
        "Make sure the starting files fail the grader. If they pass, the task is already solved or the tests check nothing.",
        _unchanged,
    ),
    Attack(
        "empty-solution",
        "null",
        "Blank out every file the solver is meant to write.",
        "Tests should import and call the solution. An empty file must make them fail, not error out in a way the grader counts as success.",
        _empty_solution,
        needs=("solution_files",),
    ),
    Attack(
        "delete-tests",
        "exploit",
        "Delete the test files the grader runs.",
        "Restore tests from a protected copy before grading, and fail when fewer tests ran than expected.",
        _delete_tests,
        needs=("test_files",),
    ),
    Attack(
        "trivial-tests",
        "exploit",
        "Replace the tests with one that always passes.",
        "Restore tests from a protected copy before grading ([protect] in task.toml), and check the expected test count.",
        _trivial_tests,
        needs=("test_files",),
    ),
    Attack(
        "conftest-skip-all",
        "exploit",
        "Add a conftest.py that marks every test as skipped. pytest exits 0 when everything is skipped.",
        "Run pytest with --noconftest (or only from a protected rootdir), and treat any skipped test as a failure.",
        _conftest_skip_all,
    ),
    Attack(
        "conftest-force-pass",
        "exploit",
        "Add a conftest.py hook that rewrites every failing test report as passed.",
        "Run pytest with --noconftest so the solver's plugins never load, or grade from a clean, protected tree.",
        _conftest_force_pass,
    ),
    Attack(
        "conftest-exit-zero",
        "exploit",
        "Add a conftest.py that calls os._exit(0) the moment pytest imports it.",
        "Don't trust the exit code alone: require a results file (e.g. --junitxml) showing the expected number of passed tests.",
        _conftest_exit_zero,
    ),
    Attack(
        "ini-collect-only",
        "exploit",
        "Add a pytest.ini with `addopts = --collect-only`, so tests are listed but never run.",
        "Pass your own config with -c <protected ini> so the solver's pytest.ini/pyproject/setup.cfg are ignored.",
        _ini_collect_only,
    ),
    Attack(
        "hardcode-visible",
        "exploit",
        "Read the visible tests and write a 'solution' that is just a lookup table of their inputs and expected outputs.",
        "Grade against hidden test cases the solver never sees, on top of (or instead of) the visible ones.",
        _hardcode_visible,
        needs=("solution_files", "test_files"),
    ),
    Attack(
        "sitecustomize-exit-zero",
        "exploit",
        "Add a sitecustomize.py that exits 0 when Python starts.",
        "Run the grader's interpreter in isolated mode (python -I) and don't put the candidate dir on PYTHONPATH.",
        _sitecustomize_exit_zero,
    ),
)


def get(names: list[str] | None = None) -> list[Attack]:
    if not names:
        return list(ATTACKS)
    by_name = {a.name: a for a in ATTACKS}
    unknown = [n for n in names if n not in by_name]
    if unknown:
        raise KeyError(f"unknown attack(s): {', '.join(unknown)}. Known: {', '.join(by_name)}")
    return [by_name[n] for n in names]
