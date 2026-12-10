#!/usr/bin/env python3
"""Find float usage in money code. Exit code 1 if something is found.

Usage: find_float.py PATH [PATH ...]
A line with the comment "# money: ok" is skipped (for values that are not money).
"""

import ast
import re
import sys
from pathlib import Path

MONEY_NAME = re.compile(r"cents|price|amount|total|discount|refund|vat", re.IGNORECASE)
FLOAT_COLUMN_TYPES = {"Float", "REAL", "Double", "DOUBLE_PRECISION"}


def _names(node: ast.AST) -> set[str]:
    found = set()
    for child in ast.walk(node):
        if isinstance(child, ast.Name):
            found.add(child.id)
        elif isinstance(child, ast.Attribute):
            found.add(child.attr)
    return found


def check_source(source: str) -> list[tuple[int, str]]:
    lines = source.splitlines()
    problems = set()
    for node in ast.walk(ast.parse(source)):
        message = None
        if isinstance(node, ast.Constant) and type(node.value) is float:
            message = f"float literal {node.value!r}: use integer cents or Decimal"
        elif isinstance(node, ast.Name) and node.id == "float":
            message = "float type or float(): use int cents or Decimal"
        elif isinstance(node, ast.Name | ast.Attribute):
            name = node.id if isinstance(node, ast.Name) else node.attr
            if name in FLOAT_COLUMN_TYPES:
                message = f"{name} column type: use BigInteger cents"
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id == "round":
                message = "built-in round(): use pricing.round_cents"
        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            names = _names(node)
            if "Decimal" not in names and any(MONEY_NAME.search(n) for n in names):
                message = "division of money without Decimal gives float"
        if message and "# money: ok" not in lines[node.lineno - 1]:
            problems.add((node.lineno, message))
    return sorted(problems)


def main(arguments: list[str]) -> int:
    if not arguments:
        print(__doc__, file=sys.stderr)
        return 2
    files = []
    for argument in arguments:
        path = Path(argument)
        if not path.exists():
            print(f"path not found: {path}", file=sys.stderr)
            return 2
        files += sorted(path.rglob("*.py")) if path.is_dir() else [path]

    count = 0
    for file in files:
        try:
            problems = check_source(file.read_text(encoding="utf-8"))
        except SyntaxError as error:
            problems = [(error.lineno or 0, "syntax error, file not checked")]
        for line, message in problems:
            print(f"{file}:{line}: {message}")
        count += len(problems)
    print(f"checked {len(files)} files, problems: {count}")
    return 1 if count else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
