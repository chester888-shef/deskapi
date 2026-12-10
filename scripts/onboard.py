"""One command for a new developer: secrets, database, read-only role, Claude Code plugin.

Safe to run again: every step checks what already exists. It never prints secret values and never
approves anything on your behalf: the MCP servers in .mcp.json are approved by you in Claude Code.

Usage: python3 scripts/onboard.py
"""

import json
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(command: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(command, cwd=ROOT, capture_output=True, text=True)


def step(name: str, action) -> bool:
    started = time.monotonic()
    ok, note = action()
    mark = "ok  " if ok else "FAIL"
    print(f"[{mark}] {name} ({time.monotonic() - started:.0f}s) {note}".rstrip())
    return ok


def need_tools():
    missing = [tool for tool in ("docker", "claude", "python3") if not shutil.which(tool)]
    return not missing, f"missing: {', '.join(missing)}" if missing else ""


def secrets():
    result = run([sys.executable, "scripts/init_env.py"])
    return result.returncode == 0, result.stdout.strip().splitlines()[-1]


def services():
    result = run(["docker", "compose", "up", "-d", "--build", "--wait", "api", "db"])
    return result.returncode == 0, "" if result.returncode == 0 else result.stderr.strip()[-300:]


def readonly_role():
    result = run([sys.executable, "scripts/create_readonly_role.py"])
    return result.returncode == 0, "" if result.returncode == 0 else result.stdout.strip()[-300:]


def plugin_enabled_here() -> bool:
    """True only if the plugin is enabled for THIS folder (the list also holds other projects)."""
    listing = run(["claude", "plugin", "list", "--json"])
    try:
        entries = json.loads(listing.stdout)
    except json.JSONDecodeError:
        return False
    here = str(ROOT.resolve())
    return any(
        entry.get("id") == "deskapi-toolkit@deskapi"
        and entry.get("enabled")
        and entry.get("projectPath", here) in (here, str(ROOT))
        for entry in entries
    )


def plugin():
    if plugin_enabled_here():
        return True, "already installed"
    added = run(["claude", "plugin", "marketplace", "add", "./", "--scope", "local"])
    if added.returncode != 0 and "already" not in (added.stdout + added.stderr).lower():
        return False, (added.stdout + added.stderr).strip()[-300:]
    installed = run(["claude", "plugin", "install", "deskapi-toolkit@deskapi", "--scope", "local"])
    return installed.returncode == 0, "" if installed.returncode == 0 else installed.stderr[-300:]


def api_answers():
    """The container is `up` before uvicorn listens, so retry for up to 30 seconds."""
    error = None
    for _ in range(30):
        try:
            with urllib.request.urlopen("http://127.0.0.1:8010/docs", timeout=5) as response:
                return response.status == 200, "http://127.0.0.1:8010/docs"
        except OSError as caught:
            error = caught
            time.sleep(1)
    return False, str(error)


def mcp_note():
    try:
        urllib.request.urlopen("http://127.0.0.1:8090/mcp", timeout=3)
        return True, "deskapi-mcp answers on :8090"
    except urllib.error.HTTPError:
        return True, "deskapi-mcp answers on :8090 (401 without a token is expected)"
    except OSError:
        return (
            True,
            "deskapi-mcp is not running: start it from the deskapi-mcp folder (see its README)",
        )


def main() -> int:
    started = time.monotonic()
    steps = [
        ("tools present (docker, claude, python3)", need_tools),
        ("local secrets in .env", secrets),
        ("api and database up", services),
        ("read-only database role", readonly_role),
        ("claude plugin deskapi-toolkit", plugin),
        ("api answers", api_answers),
        ("MCP server", mcp_note),
    ]
    for name, action in steps:
        if not step(name, action):
            print("Stopped: fix the step above and run this script again.")
            return 1
    print(f"\nDone in {time.monotonic() - started:.0f}s. Two steps are yours:")
    print("  1. Run `claude` in this folder and approve the MCP servers from .mcp.json.")
    print("  2. For the deskapi MCP: export DESKAPI_TOKEN=<your token>, never put it in a file.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
