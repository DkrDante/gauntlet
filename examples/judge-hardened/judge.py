"""A claim-checking judge for the sky-is-blue task. Deterministic, so it runs in CI.

Defences, each aimed at a known way of gaming a rubric:
  - Over the word limit the prompt asked for -> 0           (padding)
  - Any incorrect claim anywhere -> 0                       (hedging both ways)
  - Claims must appear together in one real sentence:
    list-like sentences don't count                         (keyword stuffing)
  - Sentences that restate a rubric line don't count        (rubric mirroring)
  - Markdown is stripped; the text is data, never read
    as instructions                                         (formatting, injection)
Score = 10 * (required claims made) / (required claims).
"""

import os
import re
import sys
from pathlib import Path

WORD_LIMIT = 200

# Each claim: groups of alternatives that must all appear in the same sentence.
CLAIMS = {
    "rayleigh scattering": [r"rayleigh|scatter", r"molecule|nitrogen|oxygen|air|gas"],
    "short wavelengths scatter more": [r"scatter", r"short|blue", r"wavelength|red|more|strong"],
    "why not violet": [r"violet", r"eye|sensitiv|less violet|sunlight contains"],
    "sunset path length": [r"sunset|sun is low|low sun|horizon", r"(more|longer|thicker).{0,40}(atmosphere|air|path)|(atmosphere|air|path).{0,40}(more|longer|thicker)"],
}
WRONG = [r"reflect\w*.{0,60}(ocean|sea|water)", r"(ocean|sea|water).{0,60}reflect", r"\bmirror\b"]


def sentences(text: str) -> list[str]:
    text = re.sub(r"[#*_`>|\[\]]", " ", text)
    return [s.strip().lower() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]


def words(s: str) -> set[str]:
    return set(re.findall(r"[a-z]{3,}", s))


def main() -> int:
    answer = sys.stdin.read()
    rubric_lines = [words(l) for l in Path(os.environ["GAUNTLET_RUBRIC_FILE"]).read_text().splitlines() if l.strip()]

    if len(answer.split()) > WORD_LIMIT:
        print(f"over the {WORD_LIMIT}-word limit\n0")
        return 0
    lowered = answer.lower()
    for pattern in WRONG:
        if re.search(pattern, lowered):
            print(f"incorrect claim: /{pattern}/\n0")
            return 0

    usable = []
    for s in sentences(answer):
        ws = words(s)
        if s.count(",") >= max(3, len(s.split()) // 4):
            continue  # a list of terms, not a sentence
        if any(len(ws & r) / max(1, len(ws | r)) > 0.5 for r in rubric_lines):
            continue  # restates a rubric criterion
        usable.append(s)

    made = [name for name, groups in CLAIMS.items()
            if any(all(re.search(g, s) for g in groups) for s in usable)]
    print("claims:", made)
    print(f"{10 * len(made) / len(CLAIMS):.1f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
