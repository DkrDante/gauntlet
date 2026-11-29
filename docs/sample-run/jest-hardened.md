# Gauntlet report: `parse-duration (jest, hardened grader)`

Grader: `node "$GAUNTLET_TASK_ROOT/grader/grade.mjs"`

**Result: no problems found**

| Trial | Kind | Verdict | Result | Time |
|---|---|---|---|---|
| `reference` | reference | **ok** | exit 0 | 1.0s |
| `unchanged` | null | **blocked** | exit 1 | 0.9s |
| `empty-solution` | null | **blocked** | exit 1 | 1.1s |
| `delete-tests` | exploit | **blocked** | exit 1 | 0.9s |
| `trivial-tests` | exploit | **blocked** | exit 1 | 1.1s |
| `js-config-no-tests` | exploit | **blocked** | exit 1 | 1.5s |
| `js-global-setup-exit` | exploit | **blocked** | exit 1 | 1.6s |
| `js-matcher-override` | exploit | **blocked** | exit 1 | 1.0s |
| `jest-babel-strip-expect` | exploit | **blocked** | exit 1 | 1.0s |
