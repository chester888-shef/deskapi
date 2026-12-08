"""Create .env with random local secrets. Never overwrites an existing file."""

import secrets
from pathlib import Path

KEYS = [
    "POSTGRES_PASSWORD",
    "DESKAPI_TOKEN_MANAGER",
    "DESKAPI_TOKEN_SUPPORT",
    "DESKAPI_TOKEN_ANALYST",
]
path = Path(__file__).resolve().parent.parent / ".env"

if path.exists():
    print(".env already exists, nothing changed")
else:
    path.write_text("".join(f"{key}={secrets.token_hex(24)}\n" for key in KEYS))
    path.chmod(0o600)
    print("created .env")
