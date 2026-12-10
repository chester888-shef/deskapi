"""PostToolUse and Stop hooks. The tools they call (ruff, pytest, git) are replaced by small fakes
that obey markers in the edited file, so the hooks run exactly as in Claude Code, from stdin."""

import json
import subprocess
import sys

import pytest

POST = "deskapi-plugin/hooks/post_edit_check.py"
STOP = "deskapi-plugin/hooks/stop_gate.py"

FAKE_RUFF = """
import sys
from pathlib import Path
mode, target = sys.argv[1], Path(sys.argv[2])
text = target.read_text()
if mode == "format" and "REFORMAT" in text:
    target.write_text(text.replace("REFORMAT", "reformatted"))
if mode == "check" and "LINT" in text:
    print(f"{target}:1:1: E501 line too long"); sys.exit(1)
"""

FAKE_TESTS = """
import sys
from pathlib import Path
files = [Path(a) for a in sys.argv[1:]]
if any("RED" in f.read_text() for f in files if f.exists()):
    print("FAILED tests/test_x.py::test_y - assert 1 == 2"); sys.exit(1)
print("3 passed in 0.5s")
"""


@pytest.fixture
def project(tmp_path, monkeypatch):
    (tmp_path / "app").mkdir()
    for name, body in (("fake_ruff.py", FAKE_RUFF), ("fake_tests.py", FAKE_TESTS)):
        (tmp_path / name).write_text(body)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    monkeypatch.setenv("DESKAPI_HOOK_RUFF", f"{sys.executable} {tmp_path}/fake_ruff.py")
    monkeypatch.setenv("DESKAPI_HOOK_TESTS", f"{sys.executable} {tmp_path}/fake_tests.py")
    return tmp_path


def call(script, payload):
    raw = payload if isinstance(payload, str) else json.dumps(payload)
    result = subprocess.run([sys.executable, script], input=raw, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout) if result.stdout.strip() else None


def edited(project, name, text, tool="Edit"):
    path = project / "app" / name
    path.write_text(text)
    return {
        "hook_event_name": "PostToolUse",
        "tool_name": tool,
        "tool_input": {"file_path": str(path)},
    }


def test_clean_edit_returns_one_short_line_of_good_news(project):
    out = call(POST, edited(project, "a.py", "x = 1\n"))
    context = out["hookSpecificOutput"]["additionalContext"]
    assert out["hookSpecificOutput"]["hookEventName"] == "PostToolUse"
    assert "ruff: ok" in context and "3 passed" in context and "decision" not in out


def test_reformatting_is_reported_so_the_agent_rereads_the_file(project):
    out = call(POST, edited(project, "a.py", "x = REFORMAT\n"))
    assert "reformatted the file" in out["hookSpecificOutput"]["additionalContext"]
    assert (project / "app" / "a.py").read_text() == "x = reformatted\n"


def test_lint_problems_block_and_skip_the_slow_tests(project):
    out = call(POST, edited(project, "a.py", "x = LINT\n"))
    assert out["decision"] == "block"
    assert "E501" in out["reason"] and "app/a.py" in out["reason"]


def test_failing_tests_block_with_the_output(project):
    out = call(POST, edited(project, "a.py", "x = RED\n"))
    assert out["decision"] == "block" and "assert 1 == 2" in out["reason"]


def test_write_and_multiedit_are_checked_too(project):
    for tool in ("Write", "MultiEdit"):
        assert call(POST, edited(project, "a.py", "x = 1\n", tool))["hookSpecificOutput"]


def test_files_that_are_not_python_or_not_ours_are_ignored(project):
    assert call(POST, edited(project, "notes.md", "RED LINT\n")) is None
    outside = project.parent / "outside.py"
    outside.write_text("RED\n")
    payload = {"tool_name": "Edit", "tool_input": {"file_path": str(outside)}}
    assert call(POST, payload) is None


def test_other_tools_and_bad_input_are_ignored(project):
    assert call(POST, {"tool_name": "Read", "tool_input": {"file_path": "x.py"}}) is None
    assert call(POST, "not json") is None


def test_missing_tools_skip_the_check_and_never_block(project, monkeypatch):
    monkeypatch.setenv("DESKAPI_HOOK_RUFF", "no-such-ruff-binary")
    out = call(POST, edited(project, "a.py", "x = RED\n"))
    assert "decision" not in out
    assert "skipped" in out["hookSpecificOutput"]["additionalContext"]


@pytest.fixture
def changed(project, monkeypatch):
    """A fake `git status` that lists the given files; the hook ignores nothing but its output."""

    def set_files(*names):
        listing = "".join(f" M {n}\n" for n in names)
        wrapper = project / "git"
        wrapper.write_text(f"#!/bin/sh\nprintf '{listing}'\n")
        wrapper.chmod(0o755)
        monkeypatch.setenv("DESKAPI_HOOK_GIT", str(wrapper))

    return set_files


def stop_payload(project, active=False):
    return {"hook_event_name": "Stop", "stop_hook_active": active, "cwd": str(project)}


def test_stop_is_blocked_while_the_tests_of_changed_code_are_red(project, changed, monkeypatch):
    (project / "app" / "a.py").write_text("RED\n")
    changed("app/a.py")
    monkeypatch.setenv("DESKAPI_HOOK_TESTS", f"{sys.executable} {project}/fake_tests.py app/a.py")
    out = call(STOP, stop_payload(project))
    assert out["decision"] == "block" and "assert 1 == 2" in out["reason"]


def test_stop_always_lets_go_when_it_already_blocked_once(project, changed, monkeypatch):
    (project / "app" / "a.py").write_text("RED\n")
    changed("app/a.py")
    monkeypatch.setenv("DESKAPI_HOOK_TESTS", f"{sys.executable} {project}/fake_tests.py app/a.py")
    assert call(STOP, stop_payload(project, active=True)) is None


def test_stop_is_open_when_tests_are_green(project, changed, monkeypatch):
    (project / "app" / "a.py").write_text("x = 1\n")
    changed("app/a.py")
    monkeypatch.setenv("DESKAPI_HOOK_TESTS", f"{sys.executable} {project}/fake_tests.py app/a.py")
    assert call(STOP, stop_payload(project)) is None


def test_stop_does_not_run_tests_when_no_python_changed(project, changed, monkeypatch):
    changed("README.md", "docs/guide.md")
    monkeypatch.setenv("DESKAPI_HOOK_TESTS", "no-such-test-runner")  # would fail if it ran
    assert call(STOP, stop_payload(project)) is None


def test_stop_is_open_when_the_test_runner_or_git_is_unavailable(project, changed, monkeypatch):
    changed("app/a.py")
    monkeypatch.setenv("DESKAPI_HOOK_TESTS", "no-such-test-runner")
    assert call(STOP, stop_payload(project)) is None
    monkeypatch.setenv("DESKAPI_HOOK_GIT", "no-such-git")
    assert call(STOP, stop_payload(project)) is None


def test_stop_ignores_bad_input(project):
    assert call(STOP, "not json") is None
