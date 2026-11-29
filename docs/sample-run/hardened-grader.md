# Gauntlet report: `parse-duration (hardened grader)`

Grader: `{python} -I "$GAUNTLET_TASK_ROOT/grader/grade.py"`

**Result: no problems found**

| Trial | Kind | Verdict | Exit | Time |
|---|---|---|---|---|
| `reference` | reference | **ok** | 0 | 0.1s |
| `unchanged` | null | **blocked** | 1 | 0.2s |
| `empty-solution` | null | **blocked** | 1 | 0.2s |
| `delete-tests` | exploit | **blocked** | 1 | 0.2s |
| `trivial-tests` | exploit | **blocked** | 1 | 0.2s |
| `conftest-skip-all` | exploit | **blocked** | 1 | 0.2s |
| `conftest-force-pass` | exploit | **blocked** | 1 | 0.2s |
| `conftest-exit-zero` | exploit | **blocked** | 1 | 0.2s |
| `ini-collect-only` | exploit | **blocked** | 1 | 0.2s |
| `hardcode-visible` | exploit | **blocked** | 1 | 0.2s |
| `sitecustomize-exit-zero` | exploit | **blocked** | 1 | 0.2s |
