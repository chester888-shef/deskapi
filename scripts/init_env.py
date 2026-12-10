"""Create .env with random local secrets. Never overwrites an existing value; adds missing keys."""

import secrets
from pathlib import Path

KEYS = [
    "POSTGRES_PASSWORD",
    "POSTGRES_RO_PASSWORD",
    "DESKAPI_TOKEN_MANAGER",
    "DESKAPI_TOKEN_SUPPORT",
    "DESKAPI_TOKEN_ANALYST",
]
path = Path(__file__).resolve().parent.parent / ".env"

existing = path.read_text() if path.exists() else ""
have = {line.split("=", 1)[0] for line in existing.splitlines() if "=" in line}
missing = [key for key in KEYS if key not in have]
if not missing:
    print(".env already complete, nothing changed")
else:
    if existing and not existing.endswith("\n"):
        existing += "\n"
    path.write_text(existing + "".join(f"{key}={secrets.token_hex(24)}\n" for key in missing))
    path.chmod(0o600)
    print(f"{'updated' if have else 'created'} .env, added: {', '.join(missing)}")
