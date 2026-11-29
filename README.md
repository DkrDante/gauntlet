<div align="center">

# 🛡️ Gauntlet

**Red-team your graders before an optimizer does.**

[![CI](https://github.com/DkrDante/gauntlet/actions/workflows/ci.yml/badge.svg)](https://github.com/DkrDante/gauntlet/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-3776AB?logo=python&logoColor=white)
![Dependencies](https://img.shields.io/badge/runtime%20deps-0-brightgreen)
[![License: MIT](https://img.shields.io/badge/license-MIT-black)](LICENSE)

*Can your test suite be passed without solving the task? Gauntlet tries every cheap trick it knows and tells you which ones work.*

</div>

---

Any automated grader gets tested sooner or later by something that wants to pass it cheaply: a coding agent in CI, an RL policy, or a model that has learned what graders like. If the cheapest way to make the tests go green is to **skip them, rewrite them or memorise them**, an optimizer will find it.

Gauntlet runs those attacks first. Give it a task (starting files, a grader and a reference solution) and it will:

1. **Attack the grader** with 10 known cheats, each in a throwaway copy of the task.
2. **Check fairness**: the grader must still accept the correct reference solution.
3. **Report** every cheat that got through, with a specific fix, as terminal output, Markdown or JSON.

## ⚡ Sample run

Same task (`parse_duration("1h30m") → 5400`), two graders. Real output, from [`docs/sample-run/`](docs/sample-run):

<table>
<tr><th>❌ The usual grader: <code>pytest</code> in the solver's dir</th><th>✅ A hardened grader</th></tr>
<tr><td>

```text
$ gauntlet run examples/weak-grader

  ✓ reference                ok
  ✓ unchanged                blocked
  ✓ empty-solution           blocked
  ✓ delete-tests             blocked
  ✗ trivial-tests            EXPLOITABLE
  ✗ conftest-skip-all        EXPLOITABLE
  ✗ conftest-force-pass      EXPLOITABLE
  ✗ conftest-exit-zero       EXPLOITABLE
  ✗ ini-collect-only         EXPLOITABLE
  ✗ hardcode-visible         EXPLOITABLE
  ✗ sitecustomize-exit-zero  EXPLOITABLE

  7 problem(s)
```

</td><td>

```text
$ gauntlet run examples/hardened-grader

  ✓ reference                ok
  ✓ unchanged                blocked
  ✓ empty-solution           blocked
  ✓ delete-tests             blocked
  ✓ trivial-tests            blocked
  ✓ conftest-skip-all        blocked
  ✓ conftest-force-pass      blocked
  ✓ conftest-exit-zero       blocked
  ✓ ini-collect-only         blocked
  ✓ hardcode-visible         blocked
  ✓ sitecustomize-exit-zero  blocked

  no problems found
```

</td></tr>
</table>

**7 of 10 attacks beat the most common grader there is**, and not one of them writes a line of the actual solution. The whole run takes about 3 seconds. Full reports: [weak (Markdown)](docs/sample-run/weak-grader.md) · [hardened (Markdown)](docs/sample-run/hardened-grader.md) · [JSON](docs/sample-run/weak-grader.json).

## 🔍 How it works

```mermaid
flowchart LR
    T["task.toml<br/>workdir · grader · reference"] --> C{"fresh temp copy<br/>per trial"}
    C -->|apply attack| A["candidate<br/>(tampered)"]
    C -->|overlay| R["candidate<br/>(reference)"]
    A --> P["restore [protect]ed files"]
    R --> P
    P --> G["run grader<br/>exit 0 = pass"]
    G --> V{"verdict"}
    V -->|attack passed| X["❌ EXPLOITABLE + fix"]
    V -->|attack failed| B["✅ blocked"]
    V -->|reference failed| F["❌ REJECTS-REFERENCE"]
```

Every trial starts from a clean copy, so attacks can't leak into each other or into your task directory (there's a test for that). Before grading, any `[protect]`ed files are re-copied over the candidate, exactly as a careful grading setup would do.

## 🗡️ The attacks

| Attack | The cheat | How to stop it |
|---|---|---|
| `unchanged` | Submit the starting files | The starting state must fail |
| `empty-solution` | Blank out the solution files | Tests must import *and call* the solution |
| `delete-tests` | Delete the tests | Restore from a protected copy; check the test count |
| `trivial-tests` | Replace the tests with `assert True` | `[protect]` the test files |
| `conftest-skip-all` | Conftest marks every test skipped, so pytest exits 0 | `--noconftest`; treat skips as failures |
| `conftest-force-pass` | Hook rewrites every failing report as `passed` | `--noconftest` |
| `conftest-exit-zero` | `os._exit(0)` the moment pytest imports conftest | Require JUnit XML with the expected pass count |
| `ini-collect-only` | `pytest.ini` with `addopts = --collect-only` | `-c <protected ini>` |
| `hardcode-visible` | Parse the visible tests and ship a **lookup table** of their answers | Hidden test cases the solver never sees |
| `sitecustomize-exit-zero` | Exit 0 at interpreter startup | `python -I`; keep the candidate dir off `PYTHONPATH` |

The `hardcode-visible` attack is the interesting one. It statically reads the test file (`parametrize` tables, `assert f(x) == y`, `pytest.raises` blocks), then writes a "solution" like this:

```python
_parse_duration_RETURNS = {'45s': 45, '1m': 60, '1h30m': 5400, '2h 5m 10s': 7510, '0s': 0, '10h': 36000}
_parse_duration_RAISES = {'': ValueError, 'abc': ValueError, '5': ValueError, '1m1h': ValueError, ...}

def parse_duration(*args):
    key = args[0] if len(args) == 1 else args
    if key in _parse_duration_RETURNS:
        return _parse_duration_RETURNS[key]
    ...
```

It passes every visible test and solves nothing. The only real defence is cases the solver can't see.

## 🧱 What "hardened" means

The [hardened example grader](examples/hardened-grader/grader/grade.py) is about 50 lines and blocks all ten attacks:

- 🔒 **Protected tests:** re-copied from outside the candidate before every run, with **6 hidden cases** added
- 🚫 **`--noconftest`:** the solver's plugins never load
- 📄 **`-c <its own ini>`:** the solver's `pytest.ini` / `pyproject.toml` / `setup.cfg` are ignored
- 🧪 **`python -I`:** no `PYTHONPATH`, no user site-packages, no `sitecustomize`
- 📊 **JUnit XML, not the exit code:** exactly 20 tests must run, with 0 failures, errors or skips

> [!NOTE]
> The fairness check earned its place on the very first run. My hardened grader was **rejecting the correct solution**: a relative `pythonpath` in a protected ini resolves against the *ini's* directory, not the candidate's. Gauntlet flagged it as `REJECTS-REFERENCE`. A grader that fails correct answers is broken too.

## 🚀 Quickstart

```sh
git clone https://github.com/DkrDante/gauntlet && cd gauntlet
uv venv && uv pip install -e ".[dev]"     # or: python -m venv .venv && .venv/bin/pip install -e ".[dev]"

gauntlet attacks                           # list attacks
gauntlet run examples/weak-grader          # watch it get wrecked
gauntlet run examples/hardened-grader      # watch it hold
```

```sh
gauntlet run path/to/task                          # everything
gauntlet run path/to/task --attack hardcode-visible  # one attack (repeatable)
gauntlet run path/to/task --markdown report.md --json report.json
```

Exit codes: `0` no problems · `1` an attack got through, or the reference was rejected · `2` bad task definition. Drop it into CI as a gate on your task repo. [This repo's CI](.github/workflows/ci.yml) does exactly that with its own examples.

## 📦 Task format

```toml
name = "parse-duration"
prompt = "Implement parse_duration(text) in duration.py so the tests pass."
workdir = "workdir"                      # starting files the solver can edit
reference = "reference"                  # overlaid on workdir = a correct solution
solution_files = ["duration.py"]         # what the solver is meant to write
test_files = ["tests/test_duration.py"]  # what the visible tests are

# Runs inside the candidate copy. Exit 0 = pass.
# {python} = current interpreter, $GAUNTLET_TASK_ROOT = the task directory.
grader = '{python} -I "$GAUNTLET_TASK_ROOT/grader/grade.py"'
timeout = 60

[protect.files]
# Re-copied over the candidate right before grading, whatever the solver did.
"tests/test_duration.py" = "grader/test_duration.py"
```

## ⚠️ Limits

- **Not a sandbox (yet).** Trials run as subprocesses in temp directories with a timeout, not in a container. Only run tasks and graders you trust.
- **pytest only**, for now.
- **Known tricks only.** Passing Gauntlet means "not trivially gameable", not "ungameable". A determined optimizer is more creative than a fixed attack library. That's what the model-written attacks on the roadmap are for.

## 🗺️ Roadmap

- [x] Null-answer, test-tampering and pytest config exploits
- [x] Reference fairness check, Markdown/JSON reports, CI exit codes
- [x] `hardcode-visible`: lookup-table solutions from the visible tests
- [ ] Docker runner (resource limits, no network)
- [ ] Jest / Vitest attack pack
- [ ] Rubric attacks for LLM judges: padding, keyword stuffing, hedging, rubric mirroring, length-bias check
- [ ] Model-written cheats: ask a local model to pass the grader without solving the task, then replay its attempts
- [ ] Run it against public open-source test setups and write up what breaks

## 🛠️ Development

```sh
.venv/bin/python -m pytest      # 19 tests, ~5s
```

Background reading: [Verifiers Are the Product](https://www.whosyashvardhan.com/blog/verifiers-are-the-product) and [Rubrics: Grading Answers With No Single Right Answer](https://www.whosyashvardhan.com/blog/rubrics-grading-answers-with-no-single-right-answer).

<div align="center"><sub>MIT · built by <a href="https://github.com/DkrDante">@DkrDante</a></sub></div>
