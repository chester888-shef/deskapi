"""Create the read-only database role `deskapi_ro` used by the Postgres MCP connector.

The guarantee lives in the database, not in the connector: even a connector that runs a write
statement is refused by Postgres. The role can read only the tables and columns listed below; it
cannot see `users` (token hashes) or the customer's name, email and free-text comment.

Usage: python3 scripts/create_readonly_role.py   (needs the db container and POSTGRES_RO_PASSWORD)
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
READABLE_TABLES = [
    "order_items", "payments", "refunds", "promo_codes", "reservations", "audit_log",
]  # fmt: skip
ORDERS_COLUMNS = [
    "id", "number", "status", "subtotal_cents", "discount_cents", "total_cents",
    "promo_code_id", "created_at",
]  # fmt: skip


def read_env() -> dict[str, str]:
    values = {}
    for line in (ROOT / ".env").read_text().splitlines():
        if "=" in line and not line.startswith("#"):
            key, value = line.split("=", 1)
            values[key] = value
    return values


def build_sql(password: str) -> str:
    tables = ", ".join(READABLE_TABLES)
    columns = ", ".join(ORDERS_COLUMNS)
    return f"""
DO $$ BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'deskapi_ro') THEN
    CREATE ROLE deskapi_ro LOGIN;
  END IF;
END $$;
ALTER ROLE deskapi_ro WITH PASSWORD '{password}' NOSUPERUSER NOCREATEDB NOCREATEROLE
  CONNECTION LIMIT 5;
ALTER ROLE deskapi_ro SET default_transaction_read_only = on;
ALTER ROLE deskapi_ro SET statement_timeout = '10s';
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM deskapi_ro;
GRANT CONNECT ON DATABASE deskapi TO deskapi_ro;
GRANT USAGE ON SCHEMA public TO deskapi_ro;
GRANT SELECT ON {tables} TO deskapi_ro;
GRANT SELECT ({columns}) ON orders TO deskapi_ro;
"""


def main() -> int:
    env = read_env()
    password = env.get("POSTGRES_RO_PASSWORD")
    if not password or not password.isalnum():
        print("POSTGRES_RO_PASSWORD is missing or not alphanumeric: run scripts/init_env.py")
        return 1
    command = [
        "docker", "compose", "exec", "-T", "db",
        "psql", "-v", "ON_ERROR_STOP=1", "-U", "deskapi", "-d", "deskapi",
    ]  # fmt: skip
    result = subprocess.run(
        command, input=build_sql(password), text=True, capture_output=True, cwd=ROOT
    )
    print(result.stdout.strip() or result.stderr.strip())
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
