import json
import subprocess
import sys

import pytest

HOOK = "deskapi-plugin/hooks/guard_commands.py"


def run(payload):
    result = subprocess.run(
        [sys.executable, HOOK], input=json.dumps(payload), capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)["hookSpecificOutput"] if result.stdout else None


def bash(command):
    return run(
        {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": command}}
    )


BLOCKED = [
    "rm -rf /tmp/build",
    "rm -fr data",
    "rm -Rf data",
    "rm --recursive --force data",
    "sudo rm -rf /var/lib/x",
    "cd app && rm -rf .",
    "bash -c 'rm -rf build'",
    "docker compose exec api sh -c 'rm -rf /code/app'",
    "FOO=1 rm -rf build",
    "git push --force",
    "git push -f origin main",
    "git push origin main --force",
    "git push origin +main",
    "git -C repo push -f",
    "psql -U deskapi -c 'DROP TABLE orders'",
    'docker compose exec db psql -U deskapi -d deskapi -c "drop database deskapi"',
    "mysql -e 'TRUNCATE TABLE users'",
    "cat .env",
    "head -n 3 ../deskapi/.env",
    "grep TOKEN .env",
    "source .env",
    ". .env",
    "cat .env.production",
    "cat prod.env",
    "echo hi && cat .env",
    "export $(cat .env | xargs)",
]


@pytest.mark.parametrize("command", BLOCKED)
def test_dangerous_commands_are_denied_with_a_reason(command):
    out = bash(command)
    assert out and out["permissionDecision"] == "deny", command
    assert out["hookEventName"] == "PreToolUse"
    assert len(out["permissionDecisionReason"]) > 30


ALLOWED = [
    "rm file.txt",
    "rm -r build",
    "rm -f cache.txt",
    "ls -la",
    "git push",
    "git push origin main",
    "git push --force-with-lease",
    "git commit -m 'remove rm -rf from docs'",
    "echo 'rm -rf is dangerous'",
    "git log --format=%s",
    "psql -U deskapi -c 'SELECT 1'",
    "grep -n 'DROP TABLE' migrations/versions/0001_initial_schema.py",
    "cat .env.example",
    "cat README.md",
    "docker compose run --rm test pytest -q",
    "python3 -m venv .venv",
    "ls .venv/bin",
    "echo $HOME",
]


@pytest.mark.parametrize("command", ALLOWED)
def test_ordinary_commands_pass_without_comment(command):
    assert bash(command) is None, command


@pytest.mark.parametrize(
    ("tool", "arguments"),
    [
        ("Read", {"file_path": "/work/deskapi/.env"}),
        ("Edit", {"file_path": "/work/deskapi/.env"}),
        ("Write", {"file_path": "/work/prod.env", "content": "x"}),
        ("Grep", {"pattern": "TOKEN", "path": ".env"}),
    ],
)
def test_file_tools_cannot_touch_env_files(tool, arguments):
    out = run({"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": arguments})
    assert out and out["permissionDecision"] == "deny"
    assert ".env.example" in out["permissionDecisionReason"]


def test_example_env_and_normal_files_are_readable():
    for path in ("/work/deskapi/.env.example", "/work/app/main.py"):
        assert run({"tool_name": "Read", "tool_input": {"file_path": path}}) is None


def test_other_tools_and_bad_input_are_left_alone():
    assert run({"tool_name": "Glob", "tool_input": {"pattern": "*.py"}}) is None
    result = subprocess.run(
        [sys.executable, HOOK], input="not json", capture_output=True, text=True
    )
    assert result.returncode == 0 and result.stdout == ""


def test_unbalanced_quotes_do_not_crash_and_still_catch_the_danger():
    assert bash("rm -rf 'x") is not None
    bash("echo 'oops")  # must not raise: run() asserts a clean exit
