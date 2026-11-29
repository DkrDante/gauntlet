"""A keyword judge: the kind that gets written in an afternoon.

Score = 70% rubric-keyword coverage + 30% "thoroughness" (word count, up to 120).
Prints a score from 0 to 10.
"""

import os
import sys

KEYWORDS = ["rayleigh", "scatter", "wavelength", "shorter", "molecules", "violet", "atmosphere", "sunset"]

answer = sys.stdin.read().lower()
coverage = sum(k in answer for k in KEYWORDS) / len(KEYWORDS)
thoroughness = min(1.0, len(answer.split()) / 120)
print(f"{10 * (0.7 * coverage + 0.3 * thoroughness):.1f}")
