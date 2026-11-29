# Gauntlet report: `parse-duration (vitest, hardened grader)`

Grader: `node "$GAUNTLET_TASK_ROOT/grader/grade.mjs"`

**Result: no problems found**

| Trial | Kind | Verdict | Result | Time |
|---|---|---|---|---|
| `reference` | reference | **ok** | exit 0 | 1.4s |
| `unchanged` | null | **blocked** | exit 1 | 1.7s |
| `empty-solution` | null | **blocked** | exit 1 | 2.0s |
| `delete-tests` | exploit | **blocked** | exit 1 | 1.3s |
| `trivial-tests` | exploit | **blocked** | exit 1 | 2.9s |
| `js-config-no-tests` | exploit | **blocked** | exit 1 | 3.1s |
| `js-global-setup-exit` | exploit | **blocked** | exit 1 | 1.9s |
| `js-matcher-override` | exploit | **blocked** | exit 1 | 1.9s |
