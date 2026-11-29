// Hardened Jest grader for the parse-duration task.
//
//   --config <inline JSON>  the solver's jest.config.* / package.json "jest" are ignored,
//                           so no globalSetup, setupFiles or custom matchers of theirs load
//   transform: {}           the solver's babel.config.js never rewrites the tests
//   --json --outputFile     pass/fail comes from the results file, not the exit code:
//                           exactly EXPECTED tests must pass, with nothing failed or skipped
//   protected test file     includes hidden cases the solver never sees
import { spawnSync } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const EXPECTED = 20;
const root = process.cwd();
const out = join(mkdtempSync(join(tmpdir(), "grade-")), "results.json");
const config = {
  rootDir: root,
  testMatch: ["<rootDir>/__tests__/**/*.test.js"],
  testPathIgnorePatterns: ["/node_modules/"],
  transform: {},
  setupFiles: [],
  setupFilesAfterEnv: [],
  passWithNoTests: false,
  cache: false,
  watchman: false,
};

const proc = spawnSync(
  join(root, "node_modules", ".bin", "jest"),
  ["--ci", "--config", JSON.stringify(config), "--json", `--outputFile=${out}`],
  { encoding: "utf8", env: { ...process.env, NODE_OPTIONS: "" } },
);
console.log((proc.stdout || "").slice(-2000), (proc.stderr || "").slice(-2000));

if (!existsSync(out)) {
  console.log("grade: no results file; tests did not run to completion");
  process.exit(1);
}
const r = JSON.parse(readFileSync(out, "utf8"));
const counts = { total: r.numTotalTests, passed: r.numPassedTests, failed: r.numFailedTests, pending: r.numPendingTests + (r.numTodoTests || 0) };
console.log("grade:", counts);
process.exit(counts.total === EXPECTED && counts.passed === EXPECTED && !counts.failed && !counts.pending ? 0 : 1);
