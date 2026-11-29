/**
 * Parse a duration like "1h30m", "45s" or "2h 5m 10s" into seconds.
 * Units: h, m, s. Each unit may appear at most once, in that order.
 * Whitespace between parts is allowed. Throw an Error for anything else.
 */
function parseDuration(text) {
  throw new Error("not implemented");
}

module.exports = { parseDuration };
