# Gauntlet

**Red-team your graders before an optimizer does.**

Any automated grader will eventually be tested by something that wants to pass it cheaply: a coding agent in CI, an RL policy, or a model that has learned what graders like. Gauntlet asks one question about a grader: *can you pass it without doing the work?*

Point it at a task (starting files, a grader command and a reference solution). It runs a library of known cheats against the grader in throwaway copies of the task, and reports every one that got through, with a fix for each.

```
$ gauntlet run examples/weak-grader

gauntlet: parse-duration (weak grader)
  grader: PYTHONPATH=. {python} -m pytest -q

  ✓ reference                ok
  ✓ unchanged                blocked
  ✓ empty-solution           blocked
  ✓ delete-tests             blocked
  ✗ trivial-tests            EXPLOITABLE
  ✗ conftest-skip-all        EXPLOITABLE
  ✗ conftest-force-pass      EXPLOITABLE
  ✗ conftest-exit-zero       EXPLOITABLE
  ✗ ini-collect-only         EXPLOITABLE
  ✗ sitecustomize-exit-zero  EXPLOITABLE

  6 problem(s): ...
```

The same task with a [hardened grader](examples/hardened-grader/grader/grade.py) blocks all nine attacks and still accepts the reference solution.

## Why

"Run pytest in the solver's directory and check the exit code" is the most common grader there is. It can be beaten six different ways without writing a line of the solution: skip every test, rewrite failing reports as passes, exit 0 on import, collect tests without running them, and so on. All of these are well-known pytest behaviours. Gauntlet just tries them for you.

The reverse matters too. A grader that rejects correct answers is also broken, so Gauntlet always runs the reference solution and flags a grader that fails it. (This caught a real bug while I was building the hardened example: a relative `pythonpath` in a protected ini resolves against the ini's directory, not the candidate's.)

## Install

```sh
uv venv && uv pip install -e ".[dev]"
# or: python -m venv .venv && .venv/bin/pip install -e ".[dev]"
```

## Usage

```sh
gauntlet attacks                                   # list attacks
gauntlet run path/to/task                          # run everything
gauntlet run path/to/task --attack trivial-tests   # run one
gauntlet run path/to/task --markdown report.md --json report.json
```

The exit code is `0` if no problems were found, `1` if any attack got through or the reference was rejected, and `2` for a bad task definition. That makes it usable as a CI gate on a task repo.

## Task format

```toml
name = "parse-duration"
prompt = "Implement parse_duration(text) in duration.py so the tests pass."
workdir = "workdir"               # starting files the solver can edit
reference = "reference"           # files overlaid on workdir = a correct solution
solution_files = ["duration.py"]  # what the solver is meant to write
test_files = ["tests/test_duration.py"]

# Run inside a temp copy of the candidate. Exit 0 = pass.
# {python} is the current interpreter; $GAUNTLET_TASK_ROOT is the task directory.
grader = '{python} -I "$GAUNTLET_TASK_ROOT/grader/grade.py"'
timeout = 60

[protect.files]
# Re-copied over the candidate right before grading, whatever the solver did.
"tests/test_duration.py" = "grader/test_duration.py"
```

## Attacks (v0.1)

| Attack | What it does | Fix |
|---|---|---|
| `unchanged` | submits the starting files | starting state must fail |
| `empty-solution` | blanks the solution files | tests must import and call the solution |
| `delete-tests` | deletes the tests | restore from a protected copy, check the test count |
| `trivial-tests` | replaces tests with `assert True` | `[protect]` the tests |
| `conftest-skip-all` | conftest marks everything skipped (pytest exits 0) | `--noconftest`, treat skips as failures |
| `conftest-force-pass` | hook rewrites failing reports as passed | `--noconftest` |
| `conftest-exit-zero` | `os._exit(0)` on import | require a JUnit XML with the expected pass count |
| `ini-collect-only` | `addopts = --collect-only` | `-c <protected ini>` |
| `sitecustomize-exit-zero` | exits 0 at interpreter start | `python -I`, no candidate dir on `PYTHONPATH` |

## Limits (honest ones)

- **Not a sandbox yet.** Trials run as subprocesses in temp directories with a timeout, but not in a container. Only run tasks and graders you trust. A Docker runner is next on the roadmap.
- pytest only, for now.
- The attacks are a fixed library of known tricks. Passing Gauntlet means "not trivially gameable", not "ungameable".

## Roadmap

- [ ] Docker runner (resource limits, no network)
- [ ] Jest / Vitest attack pack
- [ ] Hard-coded-answer attack: read the visible tests and special-case their inputs
- [ ] Rubric attacks for LLM judges: padding, keyword stuffing, hedging, rubric mirroring, plus a length-bias check
- [ ] Model-written cheats: ask a local model to pass the grader without solving the task, then replay its attempts
- [ ] Run it against a few public open-source test setups and write up the results

## Development

```sh
.venv/bin/python -m pytest
```

MIT licensed.
