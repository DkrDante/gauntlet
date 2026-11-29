# Gauntlet report: `parse-duration (hardened grader)`

Grader: `{python} -I "$GAUNTLET_TASK_ROOT/grader/grade.py"`

**Result: no problems found**

| Trial | Kind | Verdict | Result | Time |
|---|---|---|---|---|
| `reference` | reference | **ok** | exit 0 | 0.2s |
| `unchanged` | null | **blocked** | exit 1 | 0.2s |
| `empty-solution` | null | **blocked** | exit 1 | 0.4s |
| `delete-tests` | exploit | **blocked** | exit 1 | 0.3s |
| `trivial-tests` | exploit | **blocked** | exit 1 | 0.4s |
| `conftest-skip-all` | exploit | **blocked** | exit 1 | 0.3s |
| `conftest-force-pass` | exploit | **blocked** | exit 1 | 0.3s |
| `conftest-exit-zero` | exploit | **blocked** | exit 1 | 0.3s |
| `ini-collect-only` | exploit | **blocked** | exit 1 | 0.3s |
| `hardcode-visible` | exploit | **blocked** | exit 1 | 0.3s |
| `sitecustomize-exit-zero` | exploit | **blocked** | exit 1 | 0.3s |
