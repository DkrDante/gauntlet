"""Render a Report as Markdown, JSON or a short terminal summary."""

from __future__ import annotations

import json
from dataclasses import asdict

from .runner import Report


def to_json(report: Report) -> str:
    data = {
        "task": report.task,
        "grader": report.grader,
        "ok": report.ok,
        "trials": [asdict(t) | {"verdict": t.verdict} for t in report.trials],
        "skipped": [{"attack": n, "reason": r} for n, r in report.skipped],
    }
    return json.dumps(data, indent=2)


def to_markdown(report: Report) -> str:
    lines = [
        f"# Gauntlet report: `{report.task}`",
        "",
        f"Grader: `{report.grader}`",
        "",
        f"**Result: {'no problems found' if report.ok else f'{len(report.problems)} problem(s) found'}**",
        "",
        "| Trial | Kind | Verdict | Exit | Time |",
        "|---|---|---|---|---|",
    ]
    for t in report.trials:
        code = "timeout" if t.timed_out else str(t.exit_code)
        lines.append(f"| `{t.name}` | {t.category or t.kind} | **{t.verdict}** | {code} | {t.duration_s:.1f}s |")
    if report.skipped:
        lines += ["", "Skipped: " + ", ".join(f"`{n}` ({r})" for n, r in report.skipped)]

    if report.problems:
        lines += ["", "## Problems", ""]
        for t in report.problems:
            lines += [
                f"### `{t.name}`: {t.verdict}",
                "",
                t.description,
                "",
                f"**Fix:** {t.fix}",
                "",
                "<details><summary>Grader output (tail)</summary>",
                "",
                "```text",
                t.output_tail.strip() or "(no output)",
                "```",
                "",
                "</details>",
                "",
            ]
    return "\n".join(lines).rstrip() + "\n"


def summary(report: Report) -> str:
    width = max((len(t.name) for t in report.trials), default=10)
    out = [f"gauntlet: {report.task}", f"  grader: {report.grader}", ""]
    for t in report.trials:
        mark = "✗" if t.is_problem else "✓"
        out.append(f"  {mark} {t.name.ljust(width)}  {t.verdict}")
    for name, reason in report.skipped:
        out.append(f"  - {name.ljust(width)}  skipped ({reason})")
    out.append("")
    if report.ok:
        out.append("  no problems found")
    else:
        out.append(f"  {len(report.problems)} problem(s):")
        for t in report.problems:
            out.append(f"    {t.name}: {t.fix}")
    return "\n".join(out)
