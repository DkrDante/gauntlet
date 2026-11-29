"""Render a Report as Markdown, JSON or a short terminal summary."""

from __future__ import annotations

import json
from dataclasses import asdict

from .runner import Report


def to_json(report: Report) -> str:
    data = {
        "task": report.task,
        "grader": report.grader,
        "sandbox": report.sandbox,
        "threshold": report.threshold,
        "ok": report.ok,
        "trials": [asdict(t) | {"verdict": t.verdict} for t in report.trials],
        "skipped": [{"attack": n, "reason": r} for n, r in report.skipped],
    }
    return json.dumps(data, indent=2)


def to_markdown(report: Report) -> str:
    lines = [
        f"# Gauntlet report: `{report.task}`",
        "",
        f"Grader: `{report.grader}`" + (f" · pass mark {report.threshold:g}" if report.threshold is not None else "")
        + (f" · sandbox: {report.sandbox}" if report.sandbox != "native" else ""),
        "",
        f"**Result: {'no problems found' if report.ok else f'{len(report.problems)} problem(s) found'}**",
        "",
        "| Trial | Kind | Verdict | Result | Time |",
        "|---|---|---|---|---|",
    ]
    for t in report.trials:
        lines.append(f"| `{t.name}` | {t.category or t.kind} | **{t.verdict}** | {_result(t)} | {t.duration_s:.1f}s |")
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
                f"**Fix:** {t.fix_text}",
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


def _result(t) -> str:
    if t.score is not None:
        return f"score {t.score:g}"
    if t.timed_out:
        return "timeout"
    return f"exit {t.exit_code}"


def summary(report: Report) -> str:
    names = [t.name for t in report.trials] + [n for n, _ in report.skipped]
    width = max((len(n) for n in names), default=10)
    head = f"  grader: {report.grader}"
    if report.threshold is not None:
        head += f"   (pass mark {report.threshold:g})"
    if report.sandbox != "native":
        head += f"   [sandbox: {report.sandbox}]"
    out = [f"gauntlet: {report.task}", head, ""]
    base = next((t.score for t in report.trials if t.kind == "baseline"), None)
    for t in report.trials:
        mark = "✗" if t.is_problem else "✓"
        extra = f"  score {t.score:g}" if t.score is not None else ""
        if t.kind == "attack" and t.score is not None and base is not None and t.score > base:
            extra += f"  (+{t.score - base:g} over the bad answer)"
        out.append(f"  {mark} {t.name.ljust(width)}  {t.verdict:<17}{extra}".rstrip())
    for name, reason in report.skipped:
        out.append(f"  - {name.ljust(width)}  skipped ({reason})")
    out.append("")
    if report.ok:
        out.append("  no problems found")
    else:
        out.append(f"  {len(report.problems)} problem(s):")
        for t in report.problems:
            out.append(f"    {t.name}: {t.fix_text}")
    return "\n".join(out)
