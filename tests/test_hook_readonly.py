import json
import subprocess
import sys

import pytest

HOOK = ".claude/hooks/readonly_commands.py"


def run(command, tool="Bash"):
    payload = {
        "hook_event_name": "PreToolUse",
        "tool_name": tool,
        "tool_input": {"command": command},
    }
    result = subprocess.run(
        [sys.executable, HOOK], input=json.dumps(payload), capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)["hookSpecificOutput"] if result.stdout else None


ALLOWED = [
    "git diff",
    "git diff --stat HEAD~1",
    "git diff main...HEAD -- app/refunds.py",
    "git status",
    "git status --short",
    "git log --oneline -n 20",
    "git show HEAD:app/auth.py",
    "git ls-files migrations",
    "git blame app/refunds.py",
    "python3 .claude/skills/deskapi-money/scripts/find_float.py app",
    "python3 .claude/skills/deskapi-migrations/scripts/check_migration.py migrations/x.py",
    "python3 .claude/skills/deskapi-secrets/scripts/scan_secrets.py --git",
    "python3 .claude/skills/deskapi-new-endpoint/scripts/check_auth.py app",
]


@pytest.mark.parametrize("command", ALLOWED)
def test_read_only_commands_are_allowed_without_asking(command):
    out = run(command)
    assert out and out["permissionDecision"] == "allow", command


DENIED = [
    "rm file.txt",
    "touch x",
    "git commit -m x",
    "git push",
    "git checkout .",
    "git reset --hard",
    "git branch -D main",
    "git stash",
    "git diff --output=out.txt",
    "git log --output=x",
    "git diff --ext-diff",
    "git diff --no-index /etc/passwd /dev/null",
    "git -c core.pager=sh diff",
    "git diff > patch.diff",
    "git diff | sh",
    "git diff && rm x",
    "git diff; rm x",
    "git diff $(rm x)",
    "git diff `rm x`",
    "git show HEAD:.env",
    "python3 -c 'print(1)'",
    "python3 evil.py",
    "python3 .claude/skills/deskapi-money/scripts/../../../../evil.py",
    "python3 .claude/skills/deskapi-testing/scripts/run_changed_tests.py",
    "cat app/main.py",
    "sed -i s/a/b/ app/main.py",
    "curl http://example.com",
    "",
    "git diff 'unclosed",
]


@pytest.mark.parametrize("command", DENIED)
def test_everything_else_is_denied_with_an_explanation(command):
    out = run(command)
    assert out and out["permissionDecision"] == "deny", command
    assert "read-only" in out["permissionDecisionReason"]


def test_other_tools_and_bad_input_are_left_alone():
    assert run("rm x", tool="Read") is None
    result = subprocess.run([sys.executable, HOOK], input="nope", capture_output=True, text=True)
    assert result.returncode == 0 and result.stdout == ""
