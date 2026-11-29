// Hardened Vitest grader for the parse-duration task.
//
//   --config <protected file>  the solver's vitest.config.* / vite.config.* are ignored
//   --reporter=json            pass/fail comes from the results file, not the exit code:
//                              exactly EXPECTED tests must pass, nothing failed or skipped
//   protected test file        includes hidden cases the solver never sees
import { spawnSync } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const EXPECTED = 20;
const HERE = dirname(fileURLToPath(import.meta.url));
const root = process.cwd();
const out = join(mkdtempSync(join(tmpdir(), "grade-")), "results.json");

const proc = spawnSync(
  join(root, "node_modules", ".bin", "vitest"),
  ["run", "--config", join(HERE, "vitest.config.mjs"), "--root", root, "--reporter=json", `--outputFile=${out}`],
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
