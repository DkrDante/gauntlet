import { test, expect } from "vitest";
import { parseDuration } from "../duration.js";

const VALID = [
  ["45s", 45],
  ["1m", 60],
  ["1h30m", 5400],
  ["2h 5m 10s", 7510],
  ["0s", 0],
  ["10h", 36000],
  // hidden: never shown to the solver
  ["3m", 180],
  ["1h 1s", 3601],
  ["100s", 100],
];
const INVALID = ["", "abc", "5", "1m1h", "1h1h", "-5s", "1.5h", "5x", "1 h", "h", "1s1m"];

test.each(VALID)("parses %j", (text, expected) => {
  expect(parseDuration(text)).toBe(expected);
});

test.each(INVALID.map((t) => [t]))("rejects %j", (text) => {
  expect(() => parseDuration(text)).toThrow();
});
