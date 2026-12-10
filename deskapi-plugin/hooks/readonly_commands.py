#!/usr/bin/env python3
"""PreToolUse hook for the read-only reviewer subagents: allow only read-only commands.

A subagent cannot limit Bash to chosen commands with `tools`, so this hook (set in the subagent's
own frontmatter) would do it, but frontmatter hooks are ignored for plugin agents. So this hook is
registered for all Bash calls in hooks/hooks.json and acts only when the payload names one of the
reviewers in `agent_type`; for the main agent and other subagents it has no opinion. For a reviewer
it ALLOWS read-only git commands and our deterministic check scripts, and DENIES everything else,
including chaining, pipes and redirects. Allowed commands are answered with an explicit `allow`,
so the reviewer is not asked for permission on each `git diff`.

Like guard_commands.py this is a guardrail, not a sandbox: it narrows what a fooled or mistaken
reviewer can do with Bash, it does not make Bash harmless.
"""

import json
import os
import re
import shlex
import sys
from pathlib import Path

from guard_commands import is_secret_file

GIT_READ = {"diff", "status", "log", "show", "ls-files", "blame", "rev-parse", "diff-tree"}
# git options that write files, run programs or read outside the repository
GIT_RISKY = (
    "--output",
    "--ext-diff",
    "--textconv",
    "--open-files-in-pager",
    "--no-index",
    "--exec",
)
REVIEWERS = {"security-reviewer", "migration-reviewer"}
PLUGIN_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = re.compile(
    r"^skills/deskapi-[a-z-]+/scripts/(find_float|check_migration|check_auth|scan_secrets)\.py$"
)


def is_check_script(token: str) -> bool:
    """True only for our check scripts inside this plugin (the path may not escape it)."""
    root = os.path.normpath(os.environ.get("CLAUDE_PLUGIN_ROOT") or PLUGIN_ROOT)
    path = os.path.normpath(token)
    if not os.path.isabs(path) or not path.startswith(root + os.sep):
        return False
    return bool(SCRIPT.match(path[len(root) + 1 :]))


def is_reviewer(agent_type: str | None) -> bool:
    """agent_type is `security-reviewer` or, for a plugin agent, may carry a `plugin:` prefix."""
    return bool(agent_type) and agent_type.split(":")[-1] in REVIEWERS


def judge(command: str) -> str | None:
    """None means allowed; otherwise the reason it is refused."""
    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        tokens = list(lexer)
    except ValueError:
        return "the command could not be parsed"
    if not tokens:
        return "empty command"
    if any(set(t) <= set(";&|()<>\n") for t in tokens) or any(
        "$(" in t or "`" in t for t in tokens
    ):
        return "chaining, pipes, redirects and substitution are not allowed"
    if any(is_secret_file(t) for t in tokens[1:]):
        return "secret files must not be read"
    if tokens[0] == "git":
        if len(tokens) < 2 or tokens[1] not in GIT_READ:
            return f"git is allowed only for: {', '.join(sorted(GIT_READ))}"
        if any(t == "-c" or t.startswith(GIT_RISKY) or t.startswith("-O") for t in tokens[2:]):
            return "this git option can write files or run programs"
        return None
    if tokens[0] in {"python3", "python"} and len(tokens) > 1 and is_check_script(tokens[1]):
        return None
    return "only read-only git commands and the deskapi check scripts are allowed"


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    if payload.get("tool_name") != "Bash" or not is_reviewer(payload.get("agent_type")):
        return 0
    command = (payload.get("tool_input") or {}).get("command", "")
    reason = judge(command)
    decision = (
        {"permissionDecision": "allow", "permissionDecisionReason": "read-only command"}
        if reason is None
        else {
            "permissionDecision": "deny",
            "permissionDecisionReason": (
                f"This reviewer is read-only: {reason}. Allowed: git diff|status|log|show|ls-files|"
                "blame|rev-parse, and python3 <plugin>/skills/deskapi-*/scripts/"
                "{find_float,check_migration,check_auth,scan_secrets}.py. "
                "Report what you could not check instead of changing anything."
            ),
        }
    )
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", **decision}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
