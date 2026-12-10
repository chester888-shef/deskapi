#!/usr/bin/env python3
"""Run only the tests related to changed files.

Usage: run_changed_tests.py [--list] [FILE ...]
Without FILE arguments the changed files are taken from `git status`.
--list only prints the selected tests ("ALL" means the whole suite).
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
ALL = "ALL"

# Modules whose effect is local. Every other file under app/ runs the whole suite.
RELATED = {
    "app/pricing.py": {"tests/test_pricing.py", "tests/test_api.py"},
    "app/refunds.py": {"tests/test_refunds.py", "tests/test_api.py"},
    "app/audit.py": {"tests/test_refunds.py", "tests/test_api.py"},
    "app/routers/orders.py": {"tests/test_refunds.py", "tests/test_api.py"},
    "app/routers/reports.py": {"tests/test_api.py"},
    "app/routers/reservations.py": {"tests/test_api.py"},
    "app/routers/promo_codes.py": {"tests/test_api.py"},
    "app/seed.py": {"tests/test_api.py"},
}
EVERYTHING_PREFIXES = ("app/", "migrations/", "tests/conftest.py")
EVERYTHING_FILES = {"requirements.txt", "pyproject.toml", "alembic.ini", "Dockerfile"}


def select(changed: list[str]) -> list[str]:
    selected: set[str] = set()
    for path in changed:
        if path in RELATED:
            selected |= RELATED[path]
        elif path.startswith("tests/test_") and path.endswith(".py"):
            selected.add(path)
        elif path.startswith("deskapi-plugin/skills/deskapi-") and path.endswith(".py"):
            skill = path.split("/")[2].removeprefix("deskapi-").replace("-", "_")
            selected.add(f"tests/test_skill_{skill}.py")
        elif path.startswith(EVERYTHING_PREFIXES) or path in EVERYTHING_FILES:
            return [ALL]
    return sorted(test for test in selected if (ROOT / test).exists())


def changed_files() -> list[str]:
    output = subprocess.run(
        ["git", "status", "--porcelain", "-z", "--untracked-files=all", "--no-renames"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return [entry[3:] for entry in output.split("\0") if entry]


def main(arguments: list[str]) -> int:
    only_list = "--list" in arguments
    files = [a for a in arguments if a != "--list"] or changed_files()
    tests = select(files)
    if not tests:
        print("no related tests for the changed files")
        return 0
    if only_list:
        print("\n".join(tests))
        return 0
    command = ["docker", "compose", "run", "--rm", "-T", "test", "pytest", "-q"]
    command += ["-p", "no:cacheprovider"] + ([] if tests == [ALL] else tests)
    print("running:", "all tests" if tests == [ALL] else " ".join(tests), flush=True)
    return subprocess.run(command, cwd=ROOT).returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
