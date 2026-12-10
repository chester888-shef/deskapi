"""Small helpers shared by the hooks."""

import json
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent


def project_root(payload: dict) -> Path:
    return Path(os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or os.getcwd())


def ruff_command() -> list[str]:
    """Own ruff if installed; otherwise the one in the project's test container."""
    override = os.environ.get("DESKAPI_HOOK_RUFF")
    if override:
        return shlex.split(override)
    if shutil.which("ruff"):
        return ["ruff"]
    return ["docker", "compose", "run", "--rm", "-T", "test", "ruff"]


def tests_command() -> list[str]:
    override = os.environ.get("DESKAPI_HOOK_TESTS")
    if override:
        return shlex.split(override)
    script = PLUGIN_ROOT / "skills" / "deskapi-testing" / "scripts" / "run_changed_tests.py"
    return [sys.executable, str(script)]


class Unavailable(Exception):
    """A tool the hook needs is missing or too slow: the check is skipped, never blocked."""


def run(command: list[str], root: Path, timeout: int) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(command, cwd=root, capture_output=True, text=True, timeout=timeout)
    except (FileNotFoundError, subprocess.TimeoutExpired) as error:
        raise Unavailable(f"{Path(command[0]).name}: {type(error).__name__}") from None


def tail(text: str, lines: int = 25, chars: int = 2000) -> str:
    cut = "\n".join(text.strip().splitlines()[-lines:])
    return cut[-chars:]


def emit(output: dict) -> None:
    print(json.dumps(output, ensure_ascii=False))
