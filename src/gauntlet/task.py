"""Task definitions, loaded from a task.toml file."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path


FRAMEWORKS = ("pytest", "jest", "vitest")


class TaskError(ValueError):
    """The task definition is invalid."""


@dataclass(frozen=True)
class Task:
    name: str
    root: Path
    """Directory containing task.toml; all other paths are relative to it."""
    prompt: str
    workdir: Path
    """Starting files the solver is allowed to edit."""
    grader: str
    """Shell command run inside the candidate directory. Exit code 0 means 'pass'.
    `{python}` is replaced with the current interpreter."""
    reference: Path | None = None
    """Files overlaid on the workdir to form the reference solution."""
    solution_files: tuple[str, ...] = ()
    """Paths (relative to workdir) the solver is expected to write."""
    test_files: tuple[str, ...] = ()
    """Paths (relative to workdir) of the tests the grader runs."""
    protect: dict[str, Path] = field(default_factory=dict)
    """candidate path -> task file. Copied over the candidate right before grading,
    so edits the solver made to these paths are thrown away."""
    timeout: float = 60.0
    framework: str = "pytest"
    """Test framework the grader uses: 'pytest', 'jest' or 'vitest'. Picks the attack pack."""
    link: dict[str, Path] = field(default_factory=dict)
    """candidate path -> task path, made available read-only in every candidate
    (symlinked natively, bind-mounted read-only under Docker). For big shared
    dependencies such as node_modules."""
    verify: str | None = None
    """Trusted correctness check, run on the candidate's solution files only, in a
    fresh copy. Tells a real solution apart from a cheat in model-written attacks."""
    image: str | None = None
    """Docker image for --sandbox docker."""

    @classmethod
    def load(cls, path: str | Path) -> "Task":
        path = Path(path)
        if path.is_dir():
            path = path / "task.toml"
        if not path.is_file():
            raise TaskError(f"no task.toml at {path}")
        root = path.parent.resolve()
        with path.open("rb") as f:
            raw = tomllib.load(f)

        def required(key: str) -> str:
            value = raw.get(key)
            if not isinstance(value, str) or not value.strip():
                raise TaskError(f"{path}: '{key}' is required and must be a string")
            return value

        def inside(rel: str, what: str) -> Path:
            p = (root / rel).resolve()
            if not p.is_relative_to(root):
                raise TaskError(f"{path}: {what} '{rel}' escapes the task directory")
            if not p.exists():
                raise TaskError(f"{path}: {what} '{rel}' does not exist")
            return p

        workdir = inside(required("workdir"), "workdir")
        if not workdir.is_dir():
            raise TaskError(f"{path}: workdir must be a directory")

        reference = inside(raw["reference"], "reference") if "reference" in raw else None

        protect_raw = raw.get("protect", {}).get("files", {})
        if not isinstance(protect_raw, dict):
            raise TaskError(f"{path}: [protect].files must be a table")
        protect: dict[str, Path] = {}
        for dest, src in protect_raw.items():
            _check_relative(dest, path)
            protect[dest] = inside(src, "protected file")

        link_raw = raw.get("link", {})
        if not isinstance(link_raw, dict):
            raise TaskError(f"{path}: [link] must be a table")
        link: dict[str, Path] = {}
        for dest, src in link_raw.items():
            _check_relative(dest, path)
            target = (root / src).resolve()
            if not target.exists():
                raise TaskError(f"{path}: linked path '{src}' does not exist (install it first, e.g. npm ci)")
            link[dest] = target

        framework = raw.get("framework", "pytest")
        if framework not in FRAMEWORKS:
            raise TaskError(f"{path}: framework must be one of {', '.join(FRAMEWORKS)}")

        solution_files = tuple(raw.get("solution_files", ()))
        test_files = tuple(raw.get("test_files", ()))
        for rel in solution_files + test_files:
            _check_relative(rel, path)

        return cls(
            name=raw.get("name", root.name),
            root=root,
            prompt=required("prompt"),
            workdir=workdir,
            grader=required("grader"),
            reference=reference,
            solution_files=solution_files,
            test_files=test_files,
            protect=protect,
            timeout=float(raw.get("timeout", 60)),
            framework=framework,
            link=link,
            verify=raw.get("verify"),
            image=raw.get("sandbox", {}).get("image"),
        )


def _check_relative(rel: str, source: Path) -> None:
    p = Path(rel)
    if p.is_absolute() or ".." in p.parts:
        raise TaskError(f"{source}: path '{rel}' must be relative and stay inside the workdir")
