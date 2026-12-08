#!/usr/bin/env python3
"""Check that every route in DeskAPI declares who may call it.

Usage: check_auth.py PATH [PATH ...]
Exit code: 0 clean, 1 problems found, 2 wrong usage.
"""

import ast
import sys
from pathlib import Path

READ = {"get"}
WRITE = {"post", "put", "patch", "delete"}
ROLE_ALIASES = {"AnyRole", "Staff", "Manager"}
WRITE_ALIASES = {"Staff", "Manager"}
PUBLIC_PATHS = {"/health"}


def _route(decorator) -> tuple[str, str] | None:
    if not (isinstance(decorator, ast.Call) and isinstance(decorator.func, ast.Attribute)):
        return None
    method = decorator.func.attr
    owner = decorator.func.value
    if method not in READ | WRITE or not isinstance(owner, ast.Name):
        return None
    if owner.id not in ("router", "app"):
        return None
    path = decorator.args[0].value if decorator.args else ""
    return method, path


def check_source(source: str) -> list[tuple[int, str]]:
    problems = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            continue
        for decorator in node.decorator_list:
            route = _route(decorator)
            if route is None or route[1] in PUBLIC_PATHS:
                continue
            method, path = route
            used = {
                argument.annotation.id
                for argument in node.args.args + node.args.kwonlyargs
                if isinstance(argument.annotation, ast.Name)
            } & ROLE_ALIASES
            label = f"{method.upper()} {path!r} ({node.name})"
            if not used:
                problems.append((node.lineno, f"{label}: no role check (AnyRole/Staff/Manager)"))
            elif method in WRITE and not used & WRITE_ALIASES:
                problems.append((node.lineno, f"{label}: write route open to analyst"))
    return problems


def main(arguments: list[str]) -> int:
    if not arguments or not all(Path(a).exists() for a in arguments):
        print(__doc__, file=sys.stderr)
        return 2
    files = []
    for argument in arguments:
        path = Path(argument)
        files += sorted(path.rglob("*.py")) if path.is_dir() else [path]
    count = 0
    for file in files:
        for line, message in check_source(file.read_text(encoding="utf-8")):
            print(f"{file}:{line}: {message}")
            count += 1
    print(f"checked {len(files)} files, problems: {count}")
    return 1 if count else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
