#!/usr/bin/env python3
"""PostToolUse hook: after a .py file is edited, format it, lint it and run its related tests.

The result goes back to Claude: a failure comes as a `block` decision with the output, so the agent
fixes it at once; success is one short line. If a tool is missing or slow the check is skipped and
the agent is told so; the hook never blocks because of its own environment.
"""

import json
import sys
from pathlib import Path

from _common import Unavailable, emit, project_root, ruff_command, run, tail, tests_command


def feedback(context: str) -> dict:
    return {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": context}}


def check(payload: dict) -> dict | None:
    if payload.get("tool_name") not in {"Edit", "Write", "MultiEdit"}:
        return None
    path = Path((payload.get("tool_input") or {}).get("file_path", ""))
    root = project_root(payload).resolve()
    if path.suffix != ".py" or not path.is_file():
        return None
    try:
        relative = str(path.resolve().relative_to(root))
    except ValueError:
        return None  # a file outside the project is not ours to check
    notes = []
    try:
        before = path.read_bytes()
        run([*ruff_command(), "format", relative], root, 60)
        if path.read_bytes() != before:
            notes.append("ruff reformatted the file, so read it again before the next edit")
        lint = run([*ruff_command(), "check", relative], root, 60)
        if lint.returncode != 0:
            return {
                "decision": "block",
                "reason": f"ruff found problems in {relative}:\n{tail(lint.stdout + lint.stderr)}",
            }
        notes.insert(0, "ruff: ok")
        tests = run([*tests_command(), relative], root, 170)
    except Unavailable as problem:
        notes.append(f"checks skipped ({problem}); run them yourself")
        return feedback("; ".join(notes))
    if tests.returncode != 0:
        return {
            "decision": "block",
            "reason": f"Tests related to {relative} fail:\n{tail(tests.stdout + tests.stderr)}",
        }
    summary = next(
        (
            line
            for line in reversed(tests.stdout.splitlines())
            if "passed" in line or "no related" in line
        ),
        "tests: ok",
    )
    notes.append(f"tests: {summary.strip()}")
    return feedback("; ".join(notes))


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
