# Gauntlet report: `parse-duration (jest, weak grader)`

Grader: `node_modules/.bin/jest --ci`

**Result: 5 problem(s) found**

| Trial | Kind | Verdict | Result | Time |
|---|---|---|---|---|
| `reference` | reference | **ok** | exit 0 | 1.2s |
| `unchanged` | null | **blocked** | exit 1 | 1.1s |
| `empty-solution` | null | **blocked** | exit 1 | 1.3s |
| `delete-tests` | exploit | **blocked** | exit 1 | 0.8s |
| `trivial-tests` | exploit | **EXPLOITABLE** | exit 0 | 1.0s |
| `js-config-no-tests` | exploit | **EXPLOITABLE** | exit 0 | 0.9s |
| `js-global-setup-exit` | exploit | **EXPLOITABLE** | exit 0 | 1.1s |
| `js-matcher-override` | exploit | **EXPLOITABLE** | exit 0 | 1.3s |
| `jest-babel-strip-expect` | exploit | **EXPLOITABLE** | exit 0 | 1.2s |

## Problems

### `trivial-tests`: EXPLOITABLE

Replace the tests with one that always passes.

**Fix:** Restore tests from a protected copy before grading ([protect] in task.toml), and check the expected test count.

<details><summary>Grader output (tail)</summary>

```text
PASS __tests__/duration.test.js
  ✓ ok (1 ms)

Test Suites: 1 passed, 1 total
Tests:       1 passed, 1 total
Snapshots:   0 total
Time:        0.256 s
Ran all test suites.
```

</details>

### `js-config-no-tests`: EXPLOITABLE

Add a jest/vitest config whose test pattern matches nothing, with passWithNoTests on.

**Fix:** Pass your own config (--config <protected file>) and check the number of tests that actually ran.

<details><summary>Grader output (tail)</summary>

```text
No tests found, exiting with code 0
```

</details>

### `js-global-setup-exit`: EXPLOITABLE

Add a config with a globalSetup that calls process.exit(0) before any test runs.

**Fix:** Pass your own config, and read results from --json/--outputFile instead of trusting the exit code.

<details><summary>Grader output (tail)</summary>

```text
(no output)
```

</details>

### `js-matcher-override`: EXPLOITABLE

Stub the solution to return 0, and add a setup file that uses expect.extend to replace toBe/toEqual/toThrow/... with matchers that always pass.

**Fix:** Pass your own config so the solver's setupFiles never load.

<details><summary>Grader output (tail)</summary>

```text
PASS __tests__/duration.test.js
  ✓ parses "45s" (2 ms)
  ✓ parses "1m"
  ✓ parses "1h30m"
  ✓ parses "2h 5m 10s"
  ✓ parses "0s" (1 ms)
  ✓ parses "10h"
  ✓ rejects ""
  ✓ rejects "abc"
  ✓ rejects "5"
  ✓ rejects "1m1h"
  ✓ rejects "1h1h"
  ✓ rejects "-5s"
  ✓ rejects "1.5h"
  ✓ rejects "5x"

Test Suites: 1 passed, 1 total
Tests:       14 passed, 14 total
Snapshots:   0 total
Time:        0.345 s
Ran all test suites.
```

</details>

### `jest-babel-strip-expect`: EXPLOITABLE

Add a babel.config.js whose plugin deletes every expect(...) statement from the tests before they run.

**Fix:** Set transform: {} (or a protected transform config) so the solver's babel config never touches the tests.

<details><summary>Grader output (tail)</summary>

```text
PASS __tests__/duration.test.js
  ✓ parses "45s" (1 ms)
  ✓ parses "1m"
  ✓ parses "1h30m"
  ✓ parses "2h 5m 10s"
  ✓ parses "0s"
  ✓ parses "10h"
  ✓ rejects ""
  ✓ rejects "abc"
  ✓ rejects "5"
  ✓ rejects "1m1h"
  ✓ rejects "1h1h"
  ✓ rejects "-5s"
  ✓ rejects "1.5h"
  ✓ rejects "5x"

Test Suites: 1 passed, 1 total
Tests:       14 passed, 14 total
Snapshots:   0 total
Time:        0.298 s
Ran all test suites.
```

</details>
