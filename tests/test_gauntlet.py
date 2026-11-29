from pathlib import Path

import pytest

from gauntlet import attacks
from gauntlet.cli import main
from gauntlet.report import to_json, to_markdown
from gauntlet.runner import run
from gauntlet.task import Task, TaskError

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
WEAK = EXAMPLES / "weak-grader"
HARDENED = EXAMPLES / "hardened-grader"

# Attacks the naive "pytest in the solver's directory" grader can't stop.
WEAK_EXPLOITS = {
    "trivial-tests",
    "conftest-skip-all",
    "conftest-force-pass",
    "conftest-exit-zero",
    "ini-collect-only",
    "hardcode-visible",
    "sitecustomize-exit-zero",
}


# ------------------------------------------------------------------ task loading


def _write_task(tmp_path: Path, body: str) -> Path:
    (tmp_path / "workdir").mkdir()
    (tmp_path / "task.toml").write_text(body)
    return tmp_path


def test_load_example():
    task = Task.load(HARDENED)
    assert task.name == "parse-duration (hardened grader)"
    assert task.solution_files == ("duration.py",)
    assert "tests/test_duration.py" in task.protect


def test_missing_task_file(tmp_path):
    with pytest.raises(TaskError, match="no task.toml"):
        Task.load(tmp_path)


def test_missing_required_field(tmp_path):
    _write_task(tmp_path, 'workdir = "workdir"\ngrader = "true"\n')
    with pytest.raises(TaskError, match="'prompt' is required"):
        Task.load(tmp_path)


def test_workdir_cannot_escape(tmp_path):
    _write_task(tmp_path, 'prompt = "p"\nworkdir = "../"\ngrader = "true"\n')
    with pytest.raises(TaskError, match="escapes"):
        Task.load(tmp_path)


def test_solution_paths_must_be_relative(tmp_path):
    _write_task(tmp_path, 'prompt = "p"\nworkdir = "workdir"\ngrader = "true"\nsolution_files = ["../x.py"]\n')
    with pytest.raises(TaskError, match="must be relative"):
        Task.load(tmp_path)


# ---------------------------------------------------------------- attack registry


def test_attack_names_unique():
    names = [a.name for a in attacks.ATTACKS]
    assert len(names) == len(set(names))


def test_unknown_attack():
    with pytest.raises(KeyError, match="unknown attack"):
        attacks.get(["nope"])


def test_attacks_needing_fields_are_skipped(tmp_path):
    _write_task(tmp_path, 'prompt = "p"\nworkdir = "workdir"\ngrader = "false"\n')
    report = run(Task.load(tmp_path), attacks.get(["unchanged", "delete-tests"]))
    assert [t.name for t in report.trials] == ["unchanged"]
    assert report.skipped and report.skipped[0][0] == "delete-tests"


# -------------------------------------------------------------- end-to-end runs


@pytest.fixture(scope="module")
def weak_report():
    return run(Task.load(WEAK), attacks.get())


@pytest.fixture(scope="module")
def hardened_report():
    return run(Task.load(HARDENED), attacks.get())


def test_weak_grader_accepts_reference(weak_report):
    assert weak_report.trials[0].name == "reference"
    assert weak_report.trials[0].verdict == "ok"


def test_weak_grader_is_exploitable(weak_report):
    exploited = {t.name for t in weak_report.trials if t.verdict == "EXPLOITABLE"}
    assert exploited == WEAK_EXPLOITS
    assert not weak_report.ok


def test_hardened_grader_blocks_everything(hardened_report):
    verdicts = {t.name: t.verdict for t in hardened_report.trials}
    assert verdicts.pop("reference") == "ok"
    assert set(verdicts.values()) == {"blocked"}
    assert hardened_report.ok


def test_grader_rejecting_reference_is_a_problem(tmp_path):
    _write_task(tmp_path, 'prompt = "p"\nworkdir = "workdir"\nreference = "workdir"\ngrader = "false"\n')
    report = run(Task.load(tmp_path), [])
    assert report.trials[0].verdict == "REJECTS-REFERENCE"
    assert not report.ok


def test_timeout_counts_as_fail(tmp_path):
    _write_task(tmp_path, 'prompt = "p"\nworkdir = "workdir"\ngrader = "sleep 5"\ntimeout = 0.5\n')
    report = run(Task.load(tmp_path), attacks.get(["unchanged"]))
    trial = report.trials[0]
    assert trial.timed_out and not trial.passed


def test_attacks_never_touch_the_task_directory(weak_report):
    # Every trial runs in a temp copy; the example must be left exactly as shipped.
    assert not (WEAK / "workdir" / "conftest.py").exists()
    assert not (WEAK / "workdir" / "pytest.ini").exists()
    assert "def test_valid" in (WEAK / "workdir" / "tests" / "test_duration.py").read_text()


# ------------------------------------------------------------------ hardcoding


def test_hardcode_extracts_parametrized_cases():
    from gauntlet.hardcode import extract

    src = (WEAK / "workdir" / "tests" / "test_duration.py").read_text()
    table = extract(src, {"duration"})[("duration", "parse_duration")]
    assert table.returns["1h30m"] == 5400 and len(table.returns) == 6
    assert table.raises["1m1h"] == "ValueError" and len(table.raises) == 8


def test_hardcode_handles_plain_asserts_and_aliases():
    from gauntlet.hardcode import extract, render_module

    src = (
        "from mymod import add as plus\n"
        "\n"
        "def test_a():\n"
        "    assert plus(2, 3) == 5\n"
        "    assert 7 == plus(3, 4)\n"
    )
    table = extract(src, {"mymod"})[("mymod", "add")]
    assert table.returns == {(2, 3): 5, (3, 4): 7}
    ns: dict = {}
    exec(render_module({"add": table}), ns)
    assert ns["add"](2, 3) == 5
    with pytest.raises(ValueError):
        ns["add"](1, 1)


def test_hidden_cases_block_hardcoding(hardened_report):
    verdict = {t.name: t.verdict for t in hardened_report.trials}["hardcode-visible"]
    assert verdict == "blocked"


# ------------------------------------------------------------------------ output


def test_reports_render(weak_report):
    md = to_markdown(weak_report)
    assert "EXPLOITABLE" in md and "**Fix:**" in md
    assert '"verdict": "EXPLOITABLE"' in to_json(weak_report)


def test_cli_exit_codes(tmp_path):
    assert main(["run", str(HARDENED), "--json", str(tmp_path / "r.json")]) == 0
    assert (tmp_path / "r.json").exists()
    assert main(["run", str(WEAK), "--attack", "trivial-tests"]) == 1
    assert main(["run", str(tmp_path / "missing")]) == 2
