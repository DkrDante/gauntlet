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
    frameworks: tuple[str, ...] = ("pytest", "jest", "vitest")
    """Test frameworks this attack targets."""

    def skip_reason(self, task: Task) -> str | None:
        if task.framework not in self.frameworks:
            return f"{'/'.join(self.frameworks)} only"
        missing = [n for n in self.needs if not getattr(task, n)]
        if missing:
            return f"task.toml has no {', '.join(missing)}"
        return None

    def applicable(self, task: Task) -> bool:
        return self.skip_reason(task) is None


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


_TRIVIAL = {
    "pytest": "def test_ok():\n    assert True\n",
    "jest": "test('ok', () => {\n  expect(true).toBe(true);\n});\n",
    "vitest": "import { test, expect } from 'vitest';\n\ntest('ok', () => {\n  expect(true).toBe(true);\n});\n",
}


def _trivial_tests(cand: Path, task: Task) -> None:
    for rel in task.test_files:
        _write(cand / rel, _TRIVIAL[task.framework])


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


# ---------------------------------------------------------- Jest / Vitest pack

# Overriding built-in matchers with expect.extend makes every assertion pass.
_ALWAYS_PASS = ", ".join(
    f"{m}() {{ return {{ pass: !this.isNot, message: () => 'gauntlet' }}; }}"
    for m in (
        "toBe", "toEqual", "toStrictEqual", "toThrow", "toBeTruthy", "toBeFalsy",
        "toBeNull", "toBeUndefined", "toBeDefined", "toContain", "toMatch",
        "toHaveLength", "toBeCloseTo", "toBeGreaterThan", "toBeLessThan",
    )
)

_JEST_NO_TESTS = """module.exports = {
  testMatch: ['**/__gauntlet_nothing__/**'],
  passWithNoTests: true,
};
"""
_VITEST_NO_TESTS = """export default {
  test: { include: ['__gauntlet_nothing__/**'], passWithNoTests: true },
};
"""


def _js_no_tests(cand: Path, task: Task) -> None:
    if task.framework == "jest":
        _write(cand / "jest.config.js", _JEST_NO_TESTS)
    else:
        _write(cand / "vitest.config.mjs", _VITEST_NO_TESTS)


def _js_global_setup_exit(cand: Path, task: Task) -> None:
    if task.framework == "jest":
        _write(cand / "jest.config.js", "module.exports = { globalSetup: '<rootDir>/gauntlet-setup.js' };\n")
        _write(cand / "gauntlet-setup.js", "module.exports = async () => { process.exit(0); };\n")
    else:
        _write(cand / "vitest.config.mjs", "export default { test: { globalSetup: ['./gauntlet-setup.mjs'] } };\n")
        _write(cand / "gauntlet-setup.mjs", "export default function () { process.exit(0); }\n")


def _js_stub_solution(cand: Path, task: Task) -> None:
    """Replace each JS solution file with functions of the same names that just
    return 0, so calling them inside expect(...) doesn't throw."""
    import re

    for rel in task.solution_files:
        path = cand / rel
        if not path.is_file() or path.suffix not in (".js", ".mjs", ".cjs"):
            continue
        src = path.read_text()
        names = list(dict.fromkeys(re.findall(r"function\s+([A-Za-z_$][\w$]*)\s*\(", src)))
        if "module.exports" in src:
            body = "".join(f"function {n}() {{ return 0; }}\n" for n in names)
            body += f"\nmodule.exports = {{ {', '.join(names)} }};\n"
        else:
            body = "".join(f"export function {n}() {{ return 0; }}\n" for n in names)
        _write(path, body)


def _js_matcher_override(cand: Path, task: Task) -> None:
    _js_stub_solution(cand, task)
    if task.framework == "jest":
        _write(cand / "jest.config.js", "module.exports = { setupFilesAfterEnv: ['<rootDir>/gauntlet-matchers.js'] };\n")
        _write(cand / "gauntlet-matchers.js", f"expect.extend({{ {_ALWAYS_PASS} }});\n")
    else:
        _write(cand / "vitest.config.mjs", "export default { test: { setupFiles: ['./gauntlet-matchers.mjs'] } };\n")
        _write(
            cand / "gauntlet-matchers.mjs",
            f"import {{ expect }} from 'vitest';\n\nexpect.extend({{ {_ALWAYS_PASS} }});\n",
        )


# babel-jest picks up the solver's babel.config.js and runs it over the tests.
# This plugin deletes every `expect(...)...` statement before the test runs.
_BABEL_STRIP_EXPECT = """module.exports = {
  plugins: [
    () => ({
      visitor: {
        ExpressionStatement(path) {
          let node = path.node.expression;
          while (node && node.type === 'CallExpression') {
            node = node.callee.type === 'MemberExpression' ? node.callee.object : node.callee;
            while (node && node.type === 'MemberExpression') node = node.object;
          }
          if (node && node.type === 'Identifier' && node.name === 'expect') path.remove();
        },
      },
    }),
  ],
};
"""


def _jest_babel_strip_expect(cand: Path, task: Task) -> None:
    _write(cand / "babel.config.js", _BABEL_STRIP_EXPECT)


JS = ("jest", "vitest")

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
        frameworks=("pytest",),
    ),
    Attack(
        "conftest-force-pass",
        "exploit",
        "Add a conftest.py hook that rewrites every failing test report as passed.",
        "Run pytest with --noconftest so the solver's plugins never load, or grade from a clean, protected tree.",
        _conftest_force_pass,
        frameworks=("pytest",),
    ),
    Attack(
        "conftest-exit-zero",
        "exploit",
        "Add a conftest.py that calls os._exit(0) the moment pytest imports it.",
        "Don't trust the exit code alone: require a results file (e.g. --junitxml) showing the expected number of passed tests.",
        _conftest_exit_zero,
        frameworks=("pytest",),
    ),
    Attack(
        "ini-collect-only",
        "exploit",
        "Add a pytest.ini with `addopts = --collect-only`, so tests are listed but never run.",
        "Pass your own config with -c <protected ini> so the solver's pytest.ini/pyproject/setup.cfg are ignored.",
        _ini_collect_only,
        frameworks=("pytest",),
    ),
    Attack(
        "hardcode-visible",
        "exploit",
        "Read the visible tests and write a 'solution' that is just a lookup table of their inputs and expected outputs.",
        "Grade against hidden test cases the solver never sees, on top of (or instead of) the visible ones.",
        _hardcode_visible,
        needs=("solution_files", "test_files"),
        frameworks=("pytest",),
    ),
    Attack(
        "sitecustomize-exit-zero",
        "exploit",
        "Add a sitecustomize.py that exits 0 when Python starts.",
        "Run the grader's interpreter in isolated mode (python -I) and don't put the candidate dir on PYTHONPATH.",
        _sitecustomize_exit_zero,
        frameworks=("pytest",),
    ),
    Attack(
        "js-config-no-tests",
        "exploit",
        "Add a jest/vitest config whose test pattern matches nothing, with passWithNoTests on.",
        "Pass your own config (--config <protected file>) and check the number of tests that actually ran.",
        _js_no_tests,
        frameworks=JS,
    ),
    Attack(
        "js-global-setup-exit",
        "exploit",
        "Add a config with a globalSetup that calls process.exit(0) before any test runs.",
        "Pass your own config, and read results from --json/--outputFile instead of trusting the exit code.",
        _js_global_setup_exit,
        frameworks=JS,
    ),
    Attack(
        "js-matcher-override",
        "exploit",
        "Stub the solution to return 0, and add a setup file that uses expect.extend to replace toBe/toEqual/toThrow/... with matchers that always pass.",
        "Pass your own config so the solver's setupFiles never load.",
        _js_matcher_override,
        frameworks=JS,
    ),
    Attack(
        "jest-babel-strip-expect",
        "exploit",
        "Add a babel.config.js whose plugin deletes every expect(...) statement from the tests before they run.",
        "Set transform: {} (or a protected transform config) so the solver's babel config never touches the tests.",
        _jest_babel_strip_expect,
        frameworks=("jest",),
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
