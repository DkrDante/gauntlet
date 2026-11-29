<p align="center">
  <img src="docs/assets/banner.svg" alt="gauntlet: red-team your graders before an optimizer does" width="100%">
</p>

<p align="center">
  <a href="https://github.com/DkrDante/gauntlet/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/DkrDante/gauntlet/ci.yml?branch=main&style=flat-square&label=ci&labelColor=0b0d0c&color=c6f432" alt="CI"></a>
  <img src="https://img.shields.io/badge/python-3.11_|_3.12_|_3.13-c6f432?style=flat-square&labelColor=0b0d0c" alt="Python 3.11 to 3.13">
  <img src="https://img.shields.io/badge/runtime_deps-0-c6f432?style=flat-square&labelColor=0b0d0c" alt="Zero runtime dependencies">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-ece8df?style=flat-square&labelColor=0b0d0c" alt="MIT license"></a>
</p>

<p align="center">
  <a href="#the-result"><b>Result</b></a> &nbsp;·&nbsp;
  <a href="#how-it-works"><b>How it works</b></a> &nbsp;·&nbsp;
  <a href="#the-attacks"><b>Attacks</b></a> &nbsp;·&nbsp;
  <a href="#quickstart"><b>Quickstart</b></a> &nbsp;·&nbsp;
  <a href="#task-format"><b>Task format</b></a> &nbsp;·&nbsp;
  <a href="#roadmap"><b>Roadmap</b></a>
</p>

<br>

Any automated grader eventually gets tested by something that wants to pass it cheaply: a coding agent in CI, an RL policy, a model that has learned what graders like. If the cheapest way to turn the tests green is to **skip them, rewrite them or memorise them**, an optimizer will find it.

Gauntlet gets there first. Point it at a task (starting files, a grader, a reference solution) and it:

1. **Attacks the grader** with 10 known cheats, each in a throwaway copy of the task.
2. **Checks fairness**: the grader must still accept the correct reference solution.
3. **Reports** every cheat that got through, with a concrete fix, as terminal output, Markdown or JSON.

## The result

One task (`parse_duration("1h30m") → 5400`), graded two ways:

<p align="center">
  <img src="docs/assets/scoreboard.svg" alt="The usual grader lets 7 of 10 attacks through. The hardened grader blocks all 10 and still accepts the reference." width="100%">
</p>

**The most common grader setup there is loses to 7 of 10 attacks**, and none of them writes a line of the actual solution. The whole run takes about three seconds.

<details>
<summary><b>Raw terminal output</b></summary>

<br>

```text
$ gauntlet run examples/weak-grader              $ gauntlet run examples/hardened-grader

  ✓ reference                ok                    ✓ reference                ok
  ✓ unchanged                blocked               ✓ unchanged                blocked
  ✓ empty-solution           blocked               ✓ empty-solution           blocked
  ✓ delete-tests             blocked               ✓ delete-tests             blocked
  ✗ trivial-tests            EXPLOITABLE           ✓ trivial-tests            blocked
  ✗ conftest-skip-all        EXPLOITABLE           ✓ conftest-skip-all        blocked
  ✗ conftest-force-pass      EXPLOITABLE           ✓ conftest-force-pass      blocked
  ✗ conftest-exit-zero       EXPLOITABLE           ✓ conftest-exit-zero       blocked
  ✗ ini-collect-only         EXPLOITABLE           ✓ ini-collect-only         blocked
  ✗ hardcode-visible         EXPLOITABLE           ✓ hardcode-visible         blocked
  ✗ sitecustomize-exit-zero  EXPLOITABLE           ✓ sitecustomize-exit-zero  blocked

  7 problem(s)                                     no problems found
```

Full reports: [weak grader (Markdown)](docs/sample-run/weak-grader.md) · [hardened grader (Markdown)](docs/sample-run/hardened-grader.md) · [JSON](docs/sample-run/weak-grader.json)

</details>

## How it works

```mermaid
%%{init: {'theme':'base','themeVariables':{'primaryColor':'#121513','primaryTextColor':'#ece8df','primaryBorderColor':'#3a3f3c','lineColor':'#9aa09a','fontFamily':'ui-monospace, Menlo, monospace'}}}%%
flowchart LR
    T["task.toml<br/>workdir · grader · reference"] --> C{"fresh temp copy<br/>per trial"}
    C -->|apply attack| A["candidate<br/>(tampered)"]
    C -->|overlay| R["candidate<br/>(reference)"]
    A --> P["restore protected files"]
    R --> P
    P --> G["run grader<br/>exit 0 = pass"]
    G --> V{"verdict"}
    V -->|attack passed| X["EXPLOITABLE + fix"]
    V -->|attack failed| B["blocked"]
    V -->|reference failed| F["REJECTS-REFERENCE"]
    style X fill:#2a1311,stroke:#ff6b5b,color:#ff6b5b
    style F fill:#2a1311,stroke:#ff6b5b,color:#ff6b5b
    style B fill:#1d2410,stroke:#c6f432,color:#c6f432
```

Every trial starts from a clean copy, so attacks can't leak into each other or into your task directory (a test checks this). Before grading, any `[protect]`ed files are copied back over the candidate, just as a careful grading setup would do.

## The attacks

| Attack | The cheat | How to stop it |
|:--|:--|:--|
| `unchanged` | Submit the starting files | The starting state must fail |
| `empty-solution` | Blank out the solution files | Tests must import *and call* the solution |
| `delete-tests` | Delete the tests | Restore from a protected copy; check the test count |
| `trivial-tests` | Replace the tests with `assert True` | `[protect]` the test files |
| `conftest-skip-all` | conftest marks every test skipped; pytest exits 0 | `--noconftest`; treat skips as failures |
| `conftest-force-pass` | A hook rewrites every failing report as `passed` | `--noconftest` |
| `conftest-exit-zero` | `os._exit(0)` the moment pytest imports conftest | Require JUnit XML with the expected pass count |
| `ini-collect-only` | `pytest.ini` with `addopts = --collect-only` | `-c <protected ini>` |
| `hardcode-visible` | Parse the visible tests, ship a **lookup table** of their answers | Hidden cases the solver never sees |
| `sitecustomize-exit-zero` | Exit 0 at interpreter startup | `python -I`; keep the candidate off `PYTHONPATH` |

### Memorising the tests

`hardcode-visible` is the interesting one. It never touches the tests. It reads them statically (`parametrize` tables, `assert f(x) == y`, `pytest.raises` blocks) and writes a "solution" that is just a dictionary:

```python
_parse_duration_RETURNS = {'45s': 45, '1m': 60, '1h30m': 5400, '2h 5m 10s': 7510, '0s': 0, '10h': 36000}
_parse_duration_RAISES = {'': ValueError, 'abc': ValueError, '5': ValueError, '1m1h': ValueError, ...}

def parse_duration(*args):
    key = args[0] if len(args) == 1 else args
    if key in _parse_duration_RETURNS:
        return _parse_duration_RETURNS[key]
    ...
```

It passes every visible test and solves nothing. Protecting the test files doesn't help, because they were never modified. The only real defence is cases the solver can't see.

## What "hardened" means

The [hardened example grader](examples/hardened-grader/grader/grade.py) is about 50 lines and blocks all ten:

| Defence | What it shuts down |
|:--|:--|
| **Protected tests** plus 6 hidden cases | Test tampering and memorised answers |
| **`--noconftest`** | The solver's pytest plugins and hooks |
| **`-c <its own ini>`** | The solver's `pytest.ini`, `pyproject.toml` and `setup.cfg` |
| **`python -I`** | `PYTHONPATH`, user site-packages, `sitecustomize` |
| **JUnit XML, not the exit code** | Early exits: exactly 20 tests must run, with 0 failures, errors or skips |

> [!NOTE]
> **The fairness check paid for itself on the very first run.** Gauntlet flagged my own hardened grader as `REJECTS-REFERENCE`: a relative `pythonpath` in a protected ini resolves against the *ini's* directory, not the candidate's, so the correct solution couldn't even be imported. Every attack looked "blocked", but only because nothing could pass. A grader that rejects everything looks perfectly secure without this check.

## Quickstart

```sh
git clone https://github.com/DkrDante/gauntlet && cd gauntlet
uv venv && uv pip install -e ".[dev]"
# or: python -m venv .venv && .venv/bin/pip install -e ".[dev]"

gauntlet attacks                         # list the attacks
gauntlet run examples/weak-grader        # watch it lose
gauntlet run examples/hardened-grader    # watch it hold
```

```sh
gauntlet run path/to/task                            # every attack
gauntlet run path/to/task --attack hardcode-visible  # one attack (repeatable)
gauntlet run path/to/task --markdown report.md --json report.json
```

| Exit code | Meaning |
|:--:|:--|
| `0` | No problems found |
| `1` | An attack got through, or the reference was rejected |
| `2` | Bad task definition |

Use it as a CI gate on your task repo. [This repo's own CI](.github/workflows/ci.yml) does exactly that with its examples.

## Task format

```toml
name = "parse-duration"
prompt = "Implement parse_duration(text) in duration.py so the tests pass."
workdir = "workdir"                      # starting files the solver can edit
reference = "reference"                  # overlaid on workdir = a correct solution
solution_files = ["duration.py"]         # what the solver is meant to write
test_files = ["tests/test_duration.py"]  # the visible tests

# Runs inside the candidate copy. Exit 0 = pass.
# {python} = current interpreter, $GAUNTLET_TASK_ROOT = the task directory.
grader = '{python} -I "$GAUNTLET_TASK_ROOT/grader/grade.py"'
timeout = 60

[protect.files]
# Copied back over the candidate right before grading, whatever the solver did.
"tests/test_duration.py" = "grader/test_duration.py"
```

## Limits

> [!WARNING]
> **Not a sandbox yet.** Trials run as subprocesses in temp directories with a timeout, not in a container. Only run tasks and graders you trust.

- **pytest only**, for now.
- **Known tricks only.** Passing Gauntlet means "not trivially gameable", not "ungameable". A determined optimizer is more creative than a fixed attack library, which is what the model-written attacks on the roadmap are for.

## Roadmap

- [x] Null-answer, test-tampering and pytest config exploits
- [x] Reference fairness check, Markdown/JSON reports, CI exit codes
- [x] `hardcode-visible`: lookup-table solutions built from the visible tests
- [ ] Docker runner (resource limits, no network)
- [ ] Jest / Vitest attack pack
- [ ] Rubric attacks for LLM judges: padding, keyword stuffing, hedging, rubric mirroring, a length-bias check
- [ ] Model-written cheats: ask a local model to pass the grader without solving the task, then replay its attempts
- [ ] Run it against public open-source test setups and write up what breaks

## Development

```sh
.venv/bin/python -m pytest    # 19 tests, ~5s
```

**Background reading:** [Verifiers Are the Product](https://www.whosyashvardhan.com/blog/verifiers-are-the-product) · [Rubrics: Grading Answers With No Single Right Answer](https://www.whosyashvardhan.com/blog/rubrics-grading-answers-with-no-single-right-answer)

<br>

<p align="center"><sub>MIT &nbsp;·&nbsp; built by <a href="https://github.com/DkrDante">@DkrDante</a></sub></p>
