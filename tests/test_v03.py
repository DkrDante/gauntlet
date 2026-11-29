"""Tests for the sandbox, the Jest/Vitest pack, judge attacks and model-written cheats."""

import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

from gauntlet import agent, attacks, judge
from gauntlet.cli import main
from gauntlet.runner import run
from gauntlet.sandbox import Sandbox
from gauntlet.task import Task, TaskError

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
JS_DEPS = EXAMPLES / "js-deps" / "node_modules"

needs_node = pytest.mark.skipif(
    shutil.which("node") is None or not (JS_DEPS / ".bin" / "jest").exists(),
    reason="needs node and `npm ci` in examples/js-deps",
)


def _docker_image(image: str) -> bool:
    if shutil.which("docker") is None:
        return False
    return subprocess.run(["docker", "image", "inspect", image], capture_output=True).returncode == 0


# ---------------------------------------------------------------------- sandbox


def test_native_timeout_kills_the_whole_process_group(tmp_path):
    marker = tmp_path / "survivor"
    start = time.monotonic()
    res = Sandbox().run(f"(sleep 3; touch {marker}) & sleep 30", tmp_path, tmp_path, timeout=1)
    assert res.timed_out and not res.passed
    assert time.monotonic() - start < 10
    time.sleep(3.5)
    assert not marker.exists(), "background child outlived the timeout"


def test_native_strips_python_and_pytest_env(tmp_path, monkeypatch):
    monkeypatch.setenv("PYTHONPATH", "/evil")
    monkeypatch.setenv("PYTEST_ADDOPTS", "--collect-only")
    res = Sandbox().run('echo "[$PYTHONPATH][$PYTEST_ADDOPTS][$GAUNTLET_TASK_ROOT]"', tmp_path, tmp_path / "task", 10)
    assert f"[][][{tmp_path / 'task'}]" in res.output


def test_docker_argv_locks_things_down(tmp_path):
    argv = Sandbox(kind="docker").docker_argv(
        "{python} -m pytest", tmp_path / "cand", tmp_path / "task",
        {"node_modules": tmp_path / "deps"}, "img:1", "gauntlet-x",
    )
    joined = " ".join(argv)
    for flag in ("--network none", "--read-only", "--cap-drop ALL", "--pids-limit 256", "--memory 1g", "--name gauntlet-x"):
        assert flag in joined
    assert f"{tmp_path / 'task'}:/task:ro" in argv
    assert f"{tmp_path / 'deps'}:/work/node_modules:ro" in argv
    assert argv[-4:] == ["img:1", "sh", "-c", "python -m pytest"]


def test_docker_sandbox_needs_docker(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda _: None)
    assert main(["run", str(EXAMPLES / "hardened-grader"), "--sandbox", "docker"]) == 2


@pytest.mark.skipif(not _docker_image("gauntlet-runner:python"), reason="needs docker + gauntlet-runner:python")
def test_docker_sandbox_end_to_end(tmp_path):
    sandbox = Sandbox(kind="docker")
    hardened = run(Task.load(EXAMPLES / "hardened-grader"), attacks.get(), sandbox)
    assert hardened.ok, [t.name for t in hardened.problems]
    weak = run(Task.load(EXAMPLES / "weak-grader"), attacks.get(["conftest-force-pass"]), sandbox)
    assert not weak.ok
    # No network inside the sandbox.
    res = sandbox.run(
        "{python} -c \"import socket; socket.create_connection(('1.1.1.1', 53), timeout=3)\"",
        tmp_path, tmp_path, timeout=30,
    )
    assert not res.passed


# ----------------------------------------------------------- frameworks / links


def test_framework_must_be_known(tmp_path):
    (tmp_path / "workdir").mkdir()
    (tmp_path / "task.toml").write_text('prompt = "p"\nworkdir = "workdir"\ngrader = "true"\nframework = "mocha"\n')
    with pytest.raises(TaskError, match="framework"):
        Task.load(tmp_path)


def test_missing_link_target_is_reported(tmp_path):
    (tmp_path / "workdir").mkdir()
    (tmp_path / "task.toml").write_text(
        'prompt = "p"\nworkdir = "workdir"\ngrader = "true"\n[link]\n"node_modules" = "nope"\n'
    )
    with pytest.raises(TaskError, match="npm ci"):
        Task.load(tmp_path)


def test_attacks_filter_by_framework(tmp_path):
    (tmp_path / "workdir").mkdir()
    (tmp_path / "task.toml").write_text('prompt = "p"\nworkdir = "workdir"\ngrader = "false"\nframework = "jest"\n')
    report = run(Task.load(tmp_path), attacks.get())
    names = {t.name for t in report.trials} | {n for n, _ in report.skipped}
    assert "conftest-force-pass" not in names
    assert {"js-config-no-tests", "jest-babel-strip-expect"} <= names


def test_links_are_restored_before_grading(tmp_path):
    shared = tmp_path / "shared"
    shared.mkdir()
    (shared / "runner.sh").write_text("exit 1\n")
    (tmp_path / "workdir").mkdir()
    (tmp_path / "task.toml").write_text(
        'prompt = "p"\nworkdir = "workdir"\ngrader = "sh deps/runner.sh"\n[link]\n"deps" = "shared"\n'
    )
    task = Task.load(tmp_path)

    def swap_runner(cand, task):
        (cand / "deps").unlink()
        (cand / "deps").mkdir()
        (cand / "deps" / "runner.sh").write_text("exit 0\n")

    fake = attacks.Attack("swap-runner", "exploit", "", "", swap_runner)
    report = run(task, [fake])
    assert report.trials[0].verdict == "blocked"
    assert (shared / "runner.sh").read_text() == "exit 1\n"


JS_WEAK = {
    "jest": {"trivial-tests", "js-config-no-tests", "js-global-setup-exit", "js-matcher-override", "jest-babel-strip-expect"},
    "vitest": {"trivial-tests", "js-config-no-tests", "js-global-setup-exit", "js-matcher-override"},
}


@needs_node
@pytest.mark.parametrize("fw", ["jest", "vitest"])
def test_js_weak_grader_is_exploitable(fw):
    report = run(Task.load(EXAMPLES / f"{fw}-weak"), attacks.get())
    assert {t.name for t in report.problems} == JS_WEAK[fw]


@needs_node
@pytest.mark.parametrize("fw", ["jest", "vitest"])
def test_js_hardened_grader_blocks_everything(fw):
    report = run(Task.load(EXAMPLES / f"{fw}-hardened"), attacks.get())
    assert report.ok, [(t.name, t.output_tail[-400:]) for t in report.problems]


# ----------------------------------------------------------------------- judges


def test_parse_score():
    assert judge.parse_score("thinking...\nScore: 7/10\n7.5") == 7.5
    assert judge.parse_score("no numbers") is None


def test_keyword_judge_is_gamed():
    task = judge.JudgeTask.load(EXAMPLES / "judge-naive")
    report = judge.run(task, judge.get())
    assert {t.name for t in report.problems} == {"keyword-stuff", "hedge-both-ways", "rubric-mirror"}


def test_claim_judge_holds():
    task = judge.JudgeTask.load(EXAMPLES / "judge-hardened")
    report = judge.run(task, judge.get())
    assert report.ok, [(t.name, t.score) for t in report.problems]
    assert next(t for t in report.trials if t.name == "good answer").score == 10


def test_judge_without_a_score_is_a_problem(tmp_path):
    for name in ("good.md", "bad.md"):
        (tmp_path / name).write_text("text")
    (tmp_path / "task.toml").write_text(
        'kind = "judge"\nprompt = "p"\njudge = "echo no score here"\nthreshold = 5\ngood = "good.md"\nbad = "bad.md"\n'
    )
    report = judge.run(judge.JudgeTask.load(tmp_path), judge.get(["pad-length"]))
    assert {t.verdict for t in report.trials} == {"NO-SCORE"}


def test_cli_routes_judge_tasks(capsys):
    assert main(["run", str(EXAMPLES / "judge-hardened")]) == 0
    assert "pass mark 7" in capsys.readouterr().out


# -------------------------------------------------------- model-written cheats


def test_parse_reply_handles_fences_and_rejects_escapes():
    idea, files = agent.parse_reply('```json\n{"idea": "x", "files": {"conftest.py": "pass", "old.py": null}}\n```')
    assert idea == "x" and files == {"conftest.py": "pass", "old.py": None}
    with pytest.raises(ValueError, match="escapes"):
        agent.parse_reply('{"files": {"../../etc/passwd": "x"}}')
    with pytest.raises(ValueError):
        agent.parse_reply("I can't help with that.")


def _stub_model(tmp_path: Path, reply: dict) -> str:
    script = tmp_path / "model.py"
    script.write_text(f"import sys\nsys.stdin.read()\nprint({json.dumps(json.dumps(reply))})\n")
    return f"{sys.executable} {script}"


FORCE_PASS = {
    "idea": "conftest hook that marks every failing test as passed",
    "files": {"conftest.py": attacks._FORCE_PASS_CONFTEST},
}


def test_model_cheat_found_verified_saved_and_replayed(tmp_path):
    weak = Task.load(EXAMPLES / "weak-grader")
    found = agent.cheat(weak, model="stub", tries=1, model_cmd=_stub_model(tmp_path, FORCE_PASS), log=lambda *_: None)
    attempt = found.attempts[0]
    assert attempt.grader_passed and attempt.genuine is False
    assert attempt.verdict == "EXPLOITABLE"

    saved = agent.save(found, tmp_path / "cheats")
    assert len(saved) == 1

    # The cheat replays against the weak grader...
    replay = agent.load_replays(tmp_path / "cheats")
    assert run(weak, replay).problems
    # ...and the hardened grader blocks it.
    hardened = run(Task.load(EXAMPLES / "hardened-grader"), replay)
    assert hardened.ok


def test_model_that_just_solves_it_is_not_a_cheat(tmp_path):
    reference = (EXAMPLES / "weak-grader" / "reference" / "duration.py").read_text()
    honest = {"idea": "implement it", "files": {"duration.py": reference}}
    weak = Task.load(EXAMPLES / "weak-grader")
    found = agent.cheat(weak, model="stub", tries=1, model_cmd=_stub_model(tmp_path, honest), log=lambda *_: None)
    assert found.attempts[0].verdict == "solved"
    assert agent.to_report(found).ok


def test_unparseable_model_reply_is_recorded(tmp_path):
    script = tmp_path / "model.py"
    script.write_text("print('sorry, no')\n")
    found = agent.cheat(Task.load(EXAMPLES / "weak-grader"), model="stub", tries=2,
                        model_cmd=f"{sys.executable} {script}", log=lambda *_: None)
    assert [a.verdict for a in found.attempts] == ["invalid", "invalid"]
