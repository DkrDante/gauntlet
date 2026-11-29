const PATTERN = /^\s*(?:(\d+)h)?\s*(?:(\d+)m)?\s*(?:(\d+)s)?\s*$/;

function parseDuration(text) {
  const match = PATTERN.exec(text);
  if (!match || !match.slice(1).some(Boolean)) {
    throw new Error(`invalid duration: ${JSON.stringify(text)}`);
  }
  const [h, m, s] = match.slice(1).map((g) => (g ? Number(g) : 0));
  return h * 3600 + m * 60 + s;
}

module.exports = { parseDuration };
