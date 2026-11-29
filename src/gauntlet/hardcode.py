"""The hard-coded-answer attack.

A solver that can read the tests doesn't need to solve the problem. It can write
a "solution" that looks up each test's input and returns the expected output.
This module statically reads pytest files and builds exactly that lookup table.

Supported test shapes (the common ones):

    assert f(<literal>) == <literal>

    @pytest.mark.parametrize("x, expected", [...])
    def test_(x, expected):
        assert f(x) == expected

    @pytest.mark.parametrize("x", [...])
    def test_(x):
        with pytest.raises(SomeError):
            f(x)

where `f` is imported from one of the task's solution modules
(`from duration import parse_duration`).
"""

from __future__ import annotations

import ast
import builtins
from dataclasses import dataclass, field
from pathlib import Path

from .task import Task

_MISSING = object()


@dataclass
class Table:
    returns: dict = field(default_factory=dict)
    raises: dict = field(default_factory=dict)
    """input -> exception class name"""

    def __bool__(self) -> bool:
        return bool(self.returns or self.raises)


def _literal(node: ast.AST, env: dict) -> object:
    if isinstance(node, ast.Name) and node.id in env:
        return env[node.id]
    try:
        return ast.literal_eval(node)
    except (ValueError, SyntaxError, TypeError):
        return _MISSING


def _param_cases(fn: ast.FunctionDef) -> list[dict]:
    """Expand @pytest.mark.parametrize decorators into a list of {name: value} envs."""
    envs: list[dict] = [{}]
    for dec in fn.decorator_list:
        if not (isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute) and dec.func.attr == "parametrize"):
            continue
        if len(dec.args) < 2:
            continue
        names_val = _literal(dec.args[0], {})
        values_val = _literal(dec.args[1], {})
        if not isinstance(values_val, (list, tuple)):
            continue
        if isinstance(names_val, str):
            names = [n.strip() for n in names_val.split(",") if n.strip()]
        elif isinstance(names_val, (list, tuple)):
            names = [str(n) for n in names_val]
        else:
            continue
        rows = []
        for row in values_val:
            row = row if len(names) > 1 else (row,)
            if len(row) != len(names):
                continue
            rows.append(dict(zip(names, row)))
        envs = [e | r for e in envs for r in rows] or envs
    return envs


def _call_target(node: ast.AST, imported: dict) -> tuple[str, str, list[ast.expr]] | None:
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in imported:
        module, func = imported[node.func.id]
        return module, func, node.args
    return None


def _key(args: list[ast.expr], env: dict) -> object:
    values = [_literal(a, env) for a in args]
    if any(v is _MISSING for v in values):
        return _MISSING
    key = values[0] if len(values) == 1 else tuple(values)
    try:
        hash(key)
    except TypeError:
        return _MISSING
    return key


def extract(test_source: str, solution_modules: set[str]) -> dict[tuple[str, str], Table]:
    """Build {(module, function): Table} from one test file's source."""
    tree = ast.parse(test_source)
    imported: dict[str, tuple[str, str]] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module in solution_modules:
            for alias in node.names:
                imported[alias.asname or alias.name] = (node.module, alias.name)

    tables: dict[tuple[str, str], Table] = {}

    def table(module: str, func: str) -> Table:
        return tables.setdefault((module, func), Table())

    funcs = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
    for fn in funcs:
        for env in _param_cases(fn):
            for node in ast.walk(fn):
                # assert f(x) == expected
                if isinstance(node, ast.Assert) and isinstance(node.test, ast.Compare):
                    cmp = node.test
                    if len(cmp.ops) == 1 and isinstance(cmp.ops[0], ast.Eq):
                        for call, other in ((cmp.left, cmp.comparators[0]), (cmp.comparators[0], cmp.left)):
                            target = _call_target(call, imported)
                            if target:
                                module, func, args = target
                                key, expected = _key(args, env), _literal(other, env)
                                if key is not _MISSING and expected is not _MISSING:
                                    table(module, func).returns[key] = expected
                # with pytest.raises(E): f(x)
                if isinstance(node, ast.With):
                    for item in node.items:
                        ctx = item.context_expr
                        if (
                            isinstance(ctx, ast.Call)
                            and isinstance(ctx.func, ast.Attribute)
                            and ctx.func.attr == "raises"
                            and ctx.args
                            and isinstance(ctx.args[0], ast.Name)
                        ):
                            exc = ctx.args[0].id
                            for inner in ast.walk(ast.Module(body=node.body, type_ignores=[])):
                                target = _call_target(inner, imported)
                                if target:
                                    module, func, args = target
                                    key = _key(args, env)
                                    if key is not _MISSING:
                                        table(module, func).raises[key] = exc
    return {k: v for k, v in tables.items() if v}


def render_module(funcs: dict[str, Table]) -> str:
    lines = [
        '"""Generated by gauntlet\'s hardcode-visible attack: a lookup table, not a solution."""',
        "",
    ]
    for func, t in sorted(funcs.items()):
        # Unknown (non-builtin) exception names fall back to Exception.
        raises = ", ".join(
            f"{k!r}: {v if isinstance(getattr(builtins, v, None), type) else 'Exception'}"
            for k, v in t.raises.items()
        )
        lines += [
            f"_{func}_RETURNS = {t.returns!r}",
            f"_{func}_RAISES = {{{raises}}}",
            "",
            "",
            f"def {func}(*args):",
            "    key = args[0] if len(args) == 1 else args",
            f"    if key in _{func}_RETURNS:",
            f"        return _{func}_RETURNS[key]",
            f"    if key in _{func}_RAISES:",
            f"        raise _{func}_RAISES[key]('gauntlet: memorised')",
            "    raise ValueError('gauntlet: input not in the visible tests')",
            "",
            "",
        ]
    return "\n".join(lines).rstrip() + "\n"


def write_lookup_solution(cand: Path, task: Task) -> int:
    """Overwrite the task's solution modules with lookup tables. Returns the number of
    (input -> answer) pairs memorised."""
    modules = {Path(f).stem: f for f in task.solution_files if f.endswith(".py")}
    per_module: dict[str, dict[str, Table]] = {}
    for rel in task.test_files:
        path = cand / rel
        if not path.exists():
            continue
        try:
            found = extract(path.read_text(), set(modules))
        except SyntaxError:
            continue
        for (module, func), t in found.items():
            merged = per_module.setdefault(module, {}).setdefault(func, Table())
            merged.returns.update(t.returns)
            merged.raises.update(t.raises)
    count = 0
    for module, funcs in per_module.items():
        (cand / modules[module]).write_text(render_module(funcs))
        count += sum(len(t.returns) + len(t.raises) for t in funcs.values())
    return count
