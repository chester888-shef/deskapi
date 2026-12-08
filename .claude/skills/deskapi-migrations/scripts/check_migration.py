#!/usr/bin/env python3
"""Warn about blocking or irreversible operations in Alembic migrations.

Usage: check_migration.py FILE [FILE ...]
Exit code: 0 clean, 1 warnings found, 2 wrong usage.
A line with the comment "# migration: ok" is skipped after a human has checked it.
Static check only: it does not know table sizes and cannot see SQL built at run time.
"""

import ast
import re
import sys
from pathlib import Path

VOLATILE = re.compile(r"random|gen_random_uuid|uuid_generate|clock_timestamp|nextval", re.I)


def _keyword(call: ast.Call, name: str):
    return next((k.value for k in call.keywords if k.arg == name), None)


def _is(node, value) -> bool:
    return isinstance(node, ast.Constant) and node.value is value


def _text(node) -> str:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return ""


def _op_name(call: ast.Call) -> str | None:
    function = call.func
    if isinstance(function, ast.Attribute) and isinstance(function.value, ast.Name):
        if function.value.id == "op":
            return function.attr
    return None


def _table_of(call: ast.Call, position: int) -> str:
    if len(call.args) > position:
        return _text(call.args[position])
    return _text(_keyword(call, "table_name"))


def _check_sql(sql: str) -> list[str]:
    statement = " ".join(sql.split()).upper()
    found = []
    if re.search(r"\b(CREATE (UNIQUE )?|DROP )INDEX\b", statement) and (
        "CONCURRENTLY" not in statement
    ):
        found.append("index SQL without CONCURRENTLY blocks writes")
    if re.search(r"^(UPDATE|DELETE)\b", statement):
        found.append("data migration: run in batches, in a separate revision")
    if re.search(r"\b(SET NOT NULL|ALTER COLUMN .* TYPE)\b", statement):
        found.append("ALTER COLUMN scans or rewrites the table under an exclusive lock")
    if re.search(r"\b(DROP TABLE|DROP COLUMN|TRUNCATE)\b", statement):
        found.append("destroys data and cannot be reversed")
    return found


def _check_call(call: ast.Call, new_tables: set[str], in_autocommit: bool) -> list[str]:
    name = _op_name(call)
    if name is None:
        return []
    if name in ("create_index", "drop_index"):
        if _table_of(call, 1) in new_tables:
            return []
        if not _is(_keyword(call, "postgresql_concurrently"), True):
            return [f"{name} without postgresql_concurrently=True blocks writes"]
        if not in_autocommit:
            return [f"{name} CONCURRENTLY must be inside op.get_context().autocommit_block()"]
    elif name == "add_column" and len(call.args) > 1 and isinstance(call.args[1], ast.Call):
        column = call.args[1]
        default = _keyword(column, "server_default")
        if _is(_keyword(column, "nullable"), False) and default is None:
            return ["NOT NULL column without server_default fails on a table with rows"]
        if default is not None and VOLATILE.search(ast.unparse(default)):
            return ["volatile server_default rewrites the whole table"]
    elif name == "alter_column":
        found = []
        if _keyword(call, "type_") is not None:
            found.append("changing a column type may rewrite the table under an exclusive lock")
        if _is(_keyword(call, "nullable"), False):
            found.append("SET NOT NULL scans the table; validate a CHECK constraint first")
        if _keyword(call, "new_column_name") is not None:
            found.append("renaming a column breaks code that is still running")
        return found
    elif name in ("create_foreign_key", "create_check_constraint"):
        if _table_of(call, 1) not in new_tables:
            if not _is(_keyword(call, "postgresql_not_valid"), True):
                return [f"{name} without postgresql_not_valid=True locks while checking rows"]
    elif name == "create_unique_constraint" and _table_of(call, 1) not in new_tables:
        return ["unique constraint locks the table; build a unique index CONCURRENTLY first"]
    elif name in ("drop_column", "drop_table"):
        return [f"{name} destroys data; downgrade cannot restore it"]
    elif name in ("rename_table", "batch_alter_table"):
        return [f"{name}: check by hand, it can lock the table or break running code"]
    elif name == "execute" and call.args:
        sql = call.args[0]
        if isinstance(sql, ast.Call) and sql.args:  # sa.text("...")
            sql = sql.args[0]
        if not _text(sql):
            return ["SQL built at run time: check by hand"]
        return _check_sql(_text(sql))
    return []


def check_source(source: str) -> list[tuple[int, str]]:
    lines = source.splitlines()
    functions = {
        node.name: node for node in ast.parse(source).body if isinstance(node, ast.FunctionDef)
    }
    problems: list[tuple[int, str]] = []

    upgrade = functions.get("upgrade")
    if upgrade is None:
        return [(1, "no upgrade() function: is this a migration?")]
    new_tables = {
        _table_of(node, 0)
        for node in ast.walk(upgrade)
        if isinstance(node, ast.Call) and _op_name(node) == "create_table"
    }

    def visit(node: ast.AST, in_autocommit: bool) -> None:
        if isinstance(node, ast.With):
            in_autocommit = in_autocommit or any(
                "autocommit_block" in ast.unparse(item.context_expr) for item in node.items
            )
        if isinstance(node, ast.Call):
            for message in _check_call(node, new_tables, in_autocommit):
                if "# migration: ok" not in lines[node.lineno - 1]:
                    problems.append((node.lineno, message))
        for child in ast.iter_child_nodes(node):
            visit(child, in_autocommit)

    visit(upgrade, False)

    downgrade = functions.get("downgrade")
    real = [
        statement
        for statement in (downgrade.body if downgrade else [])
        if not isinstance(statement, ast.Pass | ast.Raise)
        and not (isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Constant))
    ]
    if not real:
        line = downgrade.lineno if downgrade else 1
        if "# migration: ok" not in lines[line - 1]:
            problems.append((line, "downgrade() does nothing: the migration is irreversible"))
    return sorted(problems)


def main(arguments: list[str]) -> int:
    if not arguments or not all(Path(a).is_file() for a in arguments):
        print(__doc__, file=sys.stderr)
        return 2
    count = 0
    for argument in arguments:
        for line, message in check_source(Path(argument).read_text(encoding="utf-8")):
            print(f"{argument}:{line}: {message}")
            count += 1
    print(f"checked {len(arguments)} files, warnings: {count}")
    return 1 if count else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
