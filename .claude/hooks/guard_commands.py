#!/usr/bin/env python3
"""PreToolUse hook: stop dangerous commands and reads of secret files, and say why.

Reads the hook JSON from stdin. To block, it prints a `deny` decision whose reason Claude sees,
so the agent learns what to do instead. No output means "no objection": normal permissions apply.

This is a guardrail against mistakes and against a fooled agent, not a security boundary. A
determined caller can hide a command (a script that deletes files, an encoded string, a path
built at run time). The boundary is the permission rules and the sandbox; see research/GUIDE.md.
"""

import json
import re
import shlex
import sys
from pathlib import Path

WRAPPERS = {"sudo", "command", "env", "nohup", "time", "xargs", "exec", "nice"}
SHELLS = {"bash", "sh", "zsh", "dash"}
SQL_CLIENTS = {"psql", "mysql", "sqlite3", "mariadb"}
FILE_READERS = {
    "cat", "head", "tail", "less", "more", "bat", "grep", "rg", "egrep", "sed", "awk", "nl",
    "tac", "xxd", "strings", "source", ".", "cp", "mv", "tee", "od", "hexdump", "base64",
}  # fmt: skip
DESTRUCTIVE_SQL = re.compile(r"\b(drop|truncate)\s+(table|database|schema|index|view)\b", re.I)
SAFE_ENV_FILES = {".env.example", ".env.sample", ".env.template"}
# Backstop for what tokenizing cannot see, such as `export $(cat .env)`.
ENV_BACKSTOP = re.compile(
    r"(?<![\w.-])(cat|head|tail|less|more|bat|grep|rg|sed|awk|source|xxd|strings|nl|tac)\s"
    r"[^;&|]*?(?<![\w])\.env(?![.\w-])"
)


def is_secret_file(path: str) -> bool:
    name = Path(path.strip("'\"")).name
    if name in SAFE_ENV_FILES:
        return False
    return name == ".env" or name.startswith(".env.") or name.endswith(".env")


def split_segments(command: str) -> list[list[str]]:
    lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    segments: list[list[str]] = [[]]
    for token in lexer:
        if token and set(token) <= set(";&|()\n"):
            segments.append([])
        else:
            segments[-1].append(token)
    return [s for s in segments if s]


def executable(tokens: list[str]) -> tuple[str, list[str]]:
    """The command being run and its arguments, after variable assignments and wrappers."""
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", token) or token in WRAPPERS:
            index += 1
            continue
        break
    if index >= len(tokens):
        return "", []
    return (Path(tokens[index]).name or tokens[index]), tokens[index + 1 :]


def short_flags(arguments: list[str]) -> set[str]:
    letters: set[str] = set()
    for argument in arguments:
        if argument.startswith("--"):
            letters.add(argument)
        elif argument.startswith("-") and len(argument) > 1:
            letters |= set(argument[1:])
    return letters


def check_segment(tokens: list[str]) -> str | None:
    name, arguments = executable(tokens)
    flags = short_flags(arguments)

    if name == "rm" and (flags & {"r", "R", "--recursive"}) and (flags & {"f", "--force"}):
        return (
            "Blocked: recursive forced delete (rm -rf). It cannot be undone. Delete the specific "
            "files you need with `rm <file>`, or ask the user to run this command themselves."
        )

    if name == "git" and "push" in arguments:
        forced = "--force" in arguments or "f" in short_flags(
            [a for a in arguments if a.startswith("-") and not a.startswith("--")]
        )
        if forced or any(a.startswith("+") and len(a) > 1 for a in arguments):
            return (
                "Blocked: forced git push rewrites shared history. Use a normal `git push`; if the "
                "push is rejected, fetch and rebase or merge. Ask the user before forcing."
            )

    names = {Path(t).name.lower() for t in tokens}
    if names & SQL_CLIENTS and DESTRUCTIVE_SQL.search(" ".join(tokens)):
        return (
            "Blocked: destructive SQL (DROP or TRUNCATE) through a database client. Use an "
            "Alembic migration for schema changes, and ask the user before dropping any data."
        )

    if name in FILE_READERS and any(is_secret_file(a) for a in arguments):
        return (
            "Blocked: this would print a secret file (.env). Secrets must not enter the "
            "conversation. Use .env.example to see the variable names, and ask the user for a "
            "value if you really need one."
        )

    # `bash -c "..."`: look inside the string, where the real command is.
    for position, token in enumerate(tokens[:-1]):
        if token == "-c" and Path(tokens[position - 1]).name in SHELLS if position else False:
            return check_command(tokens[position + 1])
    return None


def check_command(command: str) -> str | None:
    try:
        segments = split_segments(command)
    except ValueError:  # unbalanced quotes: look at the raw text instead
        segments = [command.split()]
    for segment in segments:
        reason = check_segment(segment)
        if reason:
            return reason
    if ENV_BACKSTOP.search(command):
        return check_segment(["cat", ".env"])
    return None


def check_path(path: str) -> str | None:
    if is_secret_file(path):
        return (
            "Blocked: .env holds secrets and must stay out of the conversation. Use .env.example "
            "for variable names, and ask the user if you need a value."
        )
    return None


def decide(payload: dict) -> str | None:
    tool = payload.get("tool_name")
    arguments = payload.get("tool_input") or {}
    if tool == "Bash":
        return check_command(arguments.get("command", ""))
    if tool in {"Read", "Edit", "Write", "MultiEdit"}:
        return check_path(arguments.get("file_path", ""))
    if tool == "Grep":
        return check_path(arguments.get("path", "") or arguments.get("glob", ""))
    return None


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0  # no objection to input that is not ours to judge
    reason = decide(payload)
    if reason:
        print(
            json.dumps(
                {
                    "hookSpecificOutput": {
                        "hookEventName": "PreToolUse",
                        "permissionDecision": "deny",
                        "permissionDecisionReason": reason,
                    }
                }
            )
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
