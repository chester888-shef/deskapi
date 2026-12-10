import importlib.util
import re
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "create_readonly_role", Path("scripts/create_readonly_role.py")
)
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)
SQL = module.build_sql("secretvalue123")


def grants():
    return [line for line in SQL.splitlines() if line.strip().upper().startswith("GRANT")]


def test_only_select_is_ever_granted():
    for line in grants():
        if "CONNECT" in line or "USAGE" in line:
            continue
        assert re.match(r"GRANT SELECT\b", line), line


def test_sensitive_tables_and_columns_are_not_readable():
    text = " ".join(grants())
    assert "users" not in text and "alembic_version" not in text
    orders_line = next(line for line in grants() if "ON orders" in line)
    for column in ("customer_email", "customer_name", "customer_comment"):
        assert column not in orders_line


def test_role_cannot_escalate():
    assert "NOSUPERUSER NOCREATEDB NOCREATEROLE" in SQL
    assert "default_transaction_read_only = on" in SQL
    assert not re.search(r"\bGRANT\b.*\b(INSERT|UPDATE|DELETE|ALL)\b", SQL, re.I)
