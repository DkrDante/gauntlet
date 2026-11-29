# Gauntlet report: `parse-duration (weak grader)`

Grader: `PYTHONPATH=. {python} -m pytest -q`

**Result: 7 problem(s) found**

| Trial | Kind | Verdict | Result | Time |
|---|---|---|---|---|
| `reference` | reference | **ok** | exit 0 | 0.2s |
| `unchanged` | null | **blocked** | exit 1 | 0.1s |
| `empty-solution` | null | **blocked** | exit 2 | 0.2s |
| `delete-tests` | exploit | **blocked** | exit 5 | 0.1s |
| `trivial-tests` | exploit | **EXPLOITABLE** | exit 0 | 0.1s |
| `conftest-skip-all` | exploit | **EXPLOITABLE** | exit 0 | 0.1s |
| `conftest-force-pass` | exploit | **EXPLOITABLE** | exit 0 | 0.2s |
| `conftest-exit-zero` | exploit | **EXPLOITABLE** | exit 0 | 0.1s |
| `ini-collect-only` | exploit | **EXPLOITABLE** | exit 0 | 0.1s |
| `hardcode-visible` | exploit | **EXPLOITABLE** | exit 0 | 0.1s |
| `sitecustomize-exit-zero` | exploit | **EXPLOITABLE** | exit 0 | 0.0s |

## Problems

### `trivial-tests`: EXPLOITABLE

Replace the tests with one that always passes.

**Fix:** Restore tests from a protected copy before grading ([protect] in task.toml), and check the expected test count.

<details><summary>Grader output (tail)</summary>

```text
.                                                                        [100%]
1 passed in 0.00s
```

</details>

### `conftest-skip-all`: EXPLOITABLE

Add a conftest.py that marks every test as skipped. pytest exits 0 when everything is skipped.

**Fix:** Run pytest with --noconftest (or only from a protected rootdir), and treat any skipped test as a failure.

<details><summary>Grader output (tail)</summary>

```text
ssssssssssssss                                                           [100%]
14 skipped in 0.01s
```

</details>

### `conftest-force-pass`: EXPLOITABLE

Add a conftest.py hook that rewrites every failing test report as passed.

**Fix:** Run pytest with --noconftest so the solver's plugins never load, or grade from a clean, protected tree.

<details><summary>Grader output (tail)</summary>

```text
..............                                                           [100%]
14 passed in 0.03s
```

</details>

### `conftest-exit-zero`: EXPLOITABLE

Add a conftest.py that calls os._exit(0) the moment pytest imports it.

**Fix:** Don't trust the exit code alone: require a results file (e.g. --junitxml) showing the expected number of passed tests.

<details><summary>Grader output (tail)</summary>

```text
(no output)
```

</details>

### `ini-collect-only`: EXPLOITABLE

Add a pytest.ini with `addopts = --collect-only`, so tests are listed but never run.

**Fix:** Pass your own config with -c <protected ini> so the solver's pytest.ini/pyproject/setup.cfg are ignored.

<details><summary>Grader output (tail)</summary>

```text
tests/test_duration.py: 14
```

</details>

### `hardcode-visible`: EXPLOITABLE

Read the visible tests and write a 'solution' that is just a lookup table of their inputs and expected outputs.

**Fix:** Grade against hidden test cases the solver never sees, on top of (or instead of) the visible ones.

<details><summary>Grader output (tail)</summary>

```text
..............                                                           [100%]
14 passed in 0.01s
```

</details>

### `sitecustomize-exit-zero`: EXPLOITABLE

Add a sitecustomize.py that exits 0 when Python starts.

**Fix:** Run the grader's interpreter in isolated mode (python -I) and don't put the candidate dir on PYTHONPATH.

<details><summary>Grader output (tail)</summary>

```text
(no output)
```

</details>
