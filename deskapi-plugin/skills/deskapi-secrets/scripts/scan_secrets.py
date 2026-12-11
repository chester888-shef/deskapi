#!/usr/bin/env python3
"""Find secrets and machine-specific paths before they reach git. Exit code 1 if found.

Usage:
  scan_secrets.py --git          scan files tracked by git, staged files, and new untracked files
  scan_secrets.py PATH [PATH..]  scan files and directories

Files ending in .gz are unpacked and scanned too, for known key formats and machine paths only.
A line with the comment "secrets: ok" is skipped (for fake values in tests and docs).
Found values are never printed, only the file, the line and the kind of problem.
"""

import gzip
import re
import subprocess
import sys
from pathlib import Path

SKIP_DIRS = {".git", ".venv", "__pycache__", ".pytest_cache", ".ruff_cache", "node_modules"}
MAX_BYTES = 2_000_000
MAX_GZ_BYTES = 50_000_000  # size after unpacking: saved agent logs are .jsonl.gz
SUPPRESS = "secrets: ok"

# Patterns are assembled from parts so this file does not match its own rules.
PATTERNS = [
    ("private key block", re.compile("-----BEGIN " + r"[A-Z ]*PRIVATE KEY-----")),
    ("AWS access key id", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b")),
    ("Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("API key (sk- style)", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}")),
    ("bearer token literal", re.compile(r"[Bb]earer\s+[A-Za-z0-9._~+/=-]{20,}")),
    ("password in URL", re.compile(r"://[^/\s:@]+:[^/\s:@${}<>]{4,}@")),
    (
        "machine-specific path",
        re.compile(
            r"(?:/Users/|/home/)(?!runner\b|user\b|app\b|<)[A-Za-z0-9._-]+/|[A-Z]:\\Users\\"
        ),
    ),
]
SECRET_ASSIGNMENT = re.compile(
    r"""(?ix)
    (?:password|passwd|secret|token|api[_-]?key|private[_-]?key)\w*   # a name like a secret
    ["']?\s*[:=]\s*
    ["']?([^\s"'#,)]{8,})                                          # the value
    """
)
ENV_REFERENCE = re.compile(r"\$\{\w+(?::-|:\?[^}]*)?\}")
PLACEHOLDER = re.compile(
    r"(?i)^(?:change.?me|example|your[-_]|xxx+|<.*>|\$\{?\w+\}?|\{\{.*\}\}|none|null|test|dummy|fake|secret|password|token)"
)


def _looks_like_value(value: str) -> bool:
    if PLACEHOLDER.match(value):
        return False
    if value.startswith(("os.", "settings.", "config.", "get_", "env", "self.")):
        return False
    return any(c.isdigit() for c in value) and any(c.isalpha() for c in value)


def check_text(text: str, heuristics: bool = True) -> list[tuple[int, str]]:
    problems = set()
    for number, line in enumerate(text.splitlines(), 1):
        if SUPPRESS in line:
            continue
        for kind, pattern in PATTERNS:
            if pattern.search(line):
                problems.add((number, kind))
        if not heuristics:
            continue
        # `${VAR}`, `${VAR:-}` and `${VAR:?message}` read a value from the environment: not a secret
        match = SECRET_ASSIGNMENT.search(ENV_REFERENCE.sub("", line))
        if match and _looks_like_value(match.group(1)):
            problems.add((number, "hard-coded secret value"))
    return sorted(problems)


def check_path_name(path: Path) -> str | None:
    name = path.name
    if name == ".env" or (name.startswith(".env.") and name != ".env.example"):
        return "environment file must not be committed (use .env.example)"
    if name.endswith((".pem", ".key", ".p12", ".pfx")) or name in {"id_rsa", "id_ed25519"}:
        return "key file must not be committed"
    return None


def check_file(path: Path) -> list[tuple[int, str]]:
    problems = []
    reason = check_path_name(path)
    if reason:
        problems.append((0, reason))
    if path.stat().st_size > MAX_BYTES:
        return problems
    packed_log = path.suffix == ".gz"
    try:
        if packed_log:  # look inside: a log can hold paths that the packed bytes hide
            with gzip.open(path, "rb") as packed:
                data = packed.read(MAX_GZ_BYTES + 1)
            if len(data) > MAX_GZ_BYTES:
                return problems
            text = data.decode("utf-8", errors="replace")
        else:
            text = path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError, EOFError):
        return problems
    # Saved agent logs and patches (evals/**/*.diff) are prose and code samples:
    # the name=value guess only produces noise there.
    saved_diff = path.suffix == ".diff" and "evals" in path.parts
    return problems + check_text(text, heuristics=not (packed_log or saved_diff))


def git_files() -> list[Path]:
    # tracked files and untracked files that are not ignored: everything that a commit could include
    result = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        print("not a git repository", file=sys.stderr)
        raise SystemExit(2)
    return [Path(line) for line in result.stdout.splitlines() if Path(line).is_file()]


def collect(arguments: list[str]) -> list[Path]:
    files = []
    for argument in arguments:
        path = Path(argument)
        if not path.exists():
            print(f"path not found: {path}", file=sys.stderr)
            raise SystemExit(2)
        if path.is_dir():
            files += [
                p for p in sorted(path.rglob("*")) if p.is_file() and not SKIP_DIRS & set(p.parts)
            ]
        else:
            files.append(path)
    return files


def main(arguments: list[str]) -> int:
    if not arguments:
        print(__doc__, file=sys.stderr)
        return 2
    files = git_files() if arguments == ["--git"] else collect(arguments)
    found = 0
    for path in files:
        if SKIP_DIRS & set(path.parts):
            continue
        for number, kind in check_file(path):
            location = f"{path}:{number}" if number else str(path)
            print(f"{location}: {kind}")
            found += 1
    if found:
        print(f"{found} problem(s). Fix them or mark a fake value with '{SUPPRESS}'.")
        return 1
    print("no secrets found")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
