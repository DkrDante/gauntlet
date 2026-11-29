# Gauntlet report: `parse-duration (vitest, weak grader)`

Grader: `node_modules/.bin/vitest run`

**Result: 4 problem(s) found**

| Trial | Kind | Verdict | Result | Time |
|---|---|---|---|---|
| `reference` | reference | **ok** | exit 0 | 1.2s |
| `unchanged` | null | **blocked** | exit 1 | 1.2s |
| `empty-solution` | null | **blocked** | exit 1 | 1.3s |
| `delete-tests` | exploit | **blocked** | exit 1 | 0.5s |
| `trivial-tests` | exploit | **EXPLOITABLE** | exit 0 | 1.2s |
| `js-config-no-tests` | exploit | **EXPLOITABLE** | exit 0 | 0.4s |
| `js-global-setup-exit` | exploit | **EXPLOITABLE** | exit 0 | 0.4s |
| `js-matcher-override` | exploit | **EXPLOITABLE** | exit 0 | 1.4s |

## Problems

### `trivial-tests`: EXPLOITABLE

Replace the tests with one that always passes.

**Fix:** Restore tests from a protected copy before grading ([protect] in task.toml), and check the expected test count.

<details><summary>Grader output (tail)</summary>

```text
RUN  v2.1.9 <tmp>

 ✓ __tests__/duration.test.js (1 test) 3ms

 Test Files  1 passed (1)
      Tests  1 passed (1)
   Start at  17:46:31
   Duration  789ms (transform 46ms, setup 0ms, collect 16ms, tests 3ms, environment 0ms, prepare 218ms)
```

</details>

### `js-config-no-tests`: EXPLOITABLE

Add a jest/vitest config whose test pattern matches nothing, with passWithNoTests on.

**Fix:** Pass your own config (--config <protected file>) and check the number of tests that actually ran.

<details><summary>Grader output (tail)</summary>

```text
RUN  v2.1.9 <tmp>

include: __gauntlet_nothing__/**
exclude:  **/node_modules/**, **/dist/**, **/cypress/**, **/.{idea,git,cache,output,temp}/**, **/{karma,rollup,webpack,vite,vitest,jest,ava,babel,nyc,cypress,tsup,build,eslint,prettier}.config.*
No test files found, exiting with code 0
```

</details>

### `js-global-setup-exit`: EXPLOITABLE

Add a config with a globalSetup that calls process.exit(0) before any test runs.

**Fix:** Pass your own config, and read results from --json/--outputFile instead of trusting the exit code.

<details><summary>Grader output (tail)</summary>

```text
RUN  v2.1.9 <tmp>
```

</details>

### `js-matcher-override`: EXPLOITABLE

Stub the solution to return 0, and add a setup file that uses expect.extend to replace toBe/toEqual/toThrow/... with matchers that always pass.

**Fix:** Pass your own config so the solver's setupFiles never load.

<details><summary>Grader output (tail)</summary>

```text
RUN  v2.1.9 <tmp>

 ✓ __tests__/duration.test.js (14 tests) 3ms

 Test Files  1 passed (1)
      Tests  14 passed (14)
   Start at  17:46:33
   Duration  1000ms (transform 37ms, setup 19ms, collect 10ms, tests 3ms, environment 0ms, prepare 151ms)
```

</details>
