#!/usr/bin/env python3
"""Stop hook: do not let the agent finish while the tests of the changed code are red.

If Python files are changed, the related tests run. Red tests block the stop and the agent
gets the output. A hook that blocks must also be able to let go, or the agent loops forever:
`stop_hook_active` means this stop already came from the hook, so it always lets the agent stop.
When docker or the tests cannot be started, the gate stays open.
"""

import json
import os
import sys

from _common import Unavailable, emit, project_root, run, tail, tests_command


def check(payload: dict) -> dict | None:
    if payload.get("stop_hook_active"):
        return None
    root = project_root(payload)
    try:
        status = run(
            [
                os.environ.get("DESKAPI_HOOK_GIT", "git"),
                "status",
                "--porcelain",
                "--untracked-files=all",
            ],
            root,
            20,
        )
        if status.returncode != 0 or not any(
            line.rstrip().endswith(".py") for line in status.stdout.splitlines()
        ):
            return None
        tests = run(tests_command(), root, 230)
    except Unavailable:
        return None
    if tests.returncode == 0:
        return None
    return {
        "decision": "block",
        "reason": (
            "Tests of the changed code fail. Fix them before you finish, or say plainly why "
            f"they cannot pass:\n{tail(tests.stdout + tests.stderr)}"
        ),
    }


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    output = check(payload)
    if output:
        emit(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
