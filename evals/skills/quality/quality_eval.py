#!/usr/bin/env python3
"""Quality eval: does a skill make the agent's result better? (task B.1)

For each task the agent runs in a clean git worktree, once WITH only that one skill (a minimal
plugin that contains nothing else) and once WITHOUT any skill. Each run is graded by a fixed
checklist: project tests, lint, hidden acceptance tests, the project's own check scripts, and for
testing tasks a mutation check (do the agent's new tests fail when the code is broken?).

The worktree holds only product code: the plugin, docs and evals are removed, so the "without"
runs cannot read the rules by browsing the repository. Agent runs use their own database
(`deskapi_qeval`), never the development one.

Runs are sequential (the test database is recreated on every test session), resumable (finished
runs are skipped) and capped by --max-cost.

  python3 evals/skills/quality/quality_eval.py setup
  python3 evals/skills/quality/quality_eval.py run --tasks money-1 --reps 1 --max-cost 3
  python3 evals/skills/quality/quality_eval.py report
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from trigger_eval import sanitize  # noqa: E402  (machine paths and .env values must not reach saved results)

REPO = HERE.parents[2]
WORKTREE = REPO.parent / "qeval-wt"  # must be under a path Docker can mount
# generated per run, outside the repo; override with QEVAL_PLUGINS
PLUGINS = Path(os.environ.get("QEVAL_PLUGINS", REPO.parent / "qeval-plugins"))
RESULTS = HERE / "results"
TASKS = json.loads((HERE / "tasks.json").read_text())
SCRIPTS = REPO / "deskapi-plugin" / "skills"
QEVAL_DB = "deskapi_qeval"
# not product code: removed from the worktree so that no run can read the rules by browsing
REMOVE = ["deskapi-plugin", "docs", "evals", "research", "issues", "scripts", "DECISIONS.md",
          "AI_LOG.md", ".claude", ".claude-plugin", ".mcp.json"]  # fmt: skip
REMOVE_TESTS = ["test_hook_guard", "test_hook_readonly", "test_hooks_feedback", "test_onboard",
                "test_readonly_role", "test_trigger_eval", "test_eval_sanitize"]  # fmt: skip
ENV = {**os.environ, "COMPOSE_PROJECT_NAME": "deskapi"}
SUFFIX = (
    "\n\nRules: work only in this repository. Run tests only with `docker compose run --rm -T test`; "
    "never start or stop services and never touch `.env`. Finish when the work is done and the full "
    "test suite passes. Do not commit."
)
ALLOWED = ("Read,Write,Edit,Grep,Glob,Skill,Bash(docker compose run:*),Bash(python3:*),"
           "Bash(git status:*),Bash(git diff:*),Bash(ls:*),Bash(cat:*),Bash(grep:*),Bash(find:*)")  # fmt: skip
DENIED = ("Bash(docker compose up:*),Bash(docker compose down:*),Bash(docker compose exec:*),"
          "Bash(git checkout:*),Bash(git reset:*),Bash(git commit:*),Bash(git push:*),Bash(rm:*)")  # fmt: skip


def sh(command, cwd=None, timeout=600, env=ENV):
    return subprocess.run(
        command, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout, check=False
    )


def setup() -> None:
    if not WORKTREE.exists():
        sh(["git", "worktree", "add", "--detach", str(WORKTREE), "master"], cwd=REPO)
    sh(
        [
            "docker",
            "compose",
            "exec",
            "-T",
            "db",
            "psql",
            "-U",
            "deskapi",
            "-d",
            "deskapi",
            "-c",
            f"CREATE DATABASE {QEVAL_DB}",
        ],
        cwd=REPO,
    )  # fmt: skip (fails harmlessly if it exists)
    skills = {task["skill"] for task in TASKS}
    for skill in skills:
        plugin = PLUGINS / skill
        shutil.rmtree(plugin, ignore_errors=True)
        (plugin / ".claude-plugin").mkdir(parents=True)
        (plugin / ".claude-plugin" / "plugin.json").write_text(
            json.dumps({"name": f"qe-{skill.removeprefix('deskapi-')}", "version": "0.0.1"})
        )
        shutil.copytree(SCRIPTS / skill, plugin / "skills" / skill)
    print(f"worktree {WORKTREE}, plugins {sorted(skills)}")


def reset_worktree() -> None:
    sh(["git", "reset", "-q", "--hard", "master"], cwd=WORKTREE)
    sh(["git", "clean", "-qfdx", "-e", ".env"], cwd=WORKTREE)
    shutil.copy(REPO / ".env", WORKTREE / ".env")
    for name in REMOVE:
        path = WORKTREE / name
        shutil.rmtree(path, ignore_errors=True) if path.is_dir() else path.unlink(missing_ok=True)
    for path in (WORKTREE / "tests").glob("test_skill_*.py"):
        path.unlink()
    for name in REMOVE_TESTS:
        (WORKTREE / "tests" / f"{name}.py").unlink(missing_ok=True)
    compose = WORKTREE / "compose.yaml"
    compose.write_text(compose.read_text().replace("@db:5432/deskapi", f"@db:5432/{QEVAL_DB}"))
    sh(["git", "add", "-A"], cwd=WORKTREE)  # the cleaned snapshot is the baseline for diffs
    sh(["git", "-c", "user.name=qeval", "-c", "user.email=q@e", "commit", "-qm", "baseline"],
       cwd=WORKTREE)  # fmt: skip


def test_names() -> set[str]:
    names = set()
    for path in (WORKTREE / "tests").glob("test_*.py"):
        for name in re.findall(r"^\s*def (test_\w+)", path.read_text(), re.M):
            names.add(f"{path.name}::{name}")
    return names


def run_agent(task: dict, arm: str) -> dict:
    command = ["claude", "-p", task["prompt"] + SUFFIX, "--model", "sonnet",
               "--setting-sources", "project", "--permission-mode", "acceptEdits", "--allowedTools", ALLOWED,
               "--disallowedTools", DENIED, "--max-budget-usd", "2",
               "--output-format", "stream-json", "--verbose", "--no-session-persistence"]  # fmt: skip
    if arm == "with":
        command += ["--plugin-dir", str(PLUGINS / task["skill"])]
    started = time.monotonic()
    try:
        done = sh(command, cwd=WORKTREE, timeout=1200)
        stdout, timed_out = done.stdout, False
    except subprocess.TimeoutExpired as error:
        stdout, timed_out = (error.stdout or b"").decode() if error.stdout else "", True
    info = {"seconds": round(time.monotonic() - started), "timed_out": timed_out, "skills_fired": [],
            "tools": {}}  # fmt: skip
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("type") == "system" and event.get("subtype") == "init":
            info["skills_available"] = [x for x in event.get("skills", []) if ":" in x]
        elif event.get("type") == "assistant":
            for block in event["message"]["content"]:
                if block.get("type") == "tool_use":
                    name = block["name"]
                    info["tools"][name] = info["tools"].get(name, 0) + 1
                    if name == "Skill":
                        info["skills_fired"].append((block.get("input") or {}).get("skill"))
        elif event.get("type") == "result":
            usage = event.get("usage") or {}
            info.update(cost_usd=event.get("total_cost_usd"), turns=event.get("num_turns"),
                        is_error=bool(event.get("is_error")), subtype=event.get("subtype"),
                        input_tokens=usage.get("input_tokens"), output_tokens=usage.get("output_tokens"),
                        cache_read=usage.get("cache_read_input_tokens"),
                        cache_write=usage.get("cache_creation_input_tokens"),
                        final=(event.get("result") or "")[:1500])  # fmt: skip
    return info


def pytest_run(args: list[str]) -> tuple[bool, str]:
    done = sh(["docker", "compose", "run", "--rm", "-T", "test", "pytest", "-q",
               "-p", "no:cacheprovider", *args], cwd=WORKTREE)  # fmt: skip
    lines = (done.stdout or done.stderr).strip().splitlines()
    return done.returncode == 0, lines[-1] if lines else ""


def changed_files() -> list[str]:
    out = sh(["git", "status", "--porcelain", "-uall"], cwd=WORKTREE).stdout
    return [line[3:] for line in out.splitlines()]


def grade(task: dict, before: set[str]) -> dict:
    files = changed_files()
    after = test_names()
    new_names = sorted(after - before)
    checks: dict[str, bool] = {}
    notes: dict[str, str] = {}
    app_files = [f for f in files if f.startswith(("app/", "migrations/")) and f.endswith(".py")]
    wanted = task["checks"]
    if "suite" in wanted:
        checks["suite"], notes["suite"] = pytest_run(["tests"])
    if "lint" in wanted:
        done = sh(["docker", "compose", "run", "--rm", "-T", "test", "ruff", "check", "."],
                  cwd=WORKTREE)  # fmt: skip
        checks["lint"] = done.returncode == 0
    if "new_tests" in wanted:
        checks["new_tests"] = len(new_names) >= 1
        notes["new_tests"] = f"{len(new_names)} new tests"
    if "hidden" in wanted:
        hidden = WORKTREE / "tests" / f"test_zz_hidden_{task['id'].replace('-', '_')}.py"
        shutil.copy(HERE / "hidden" / f"{task['id']}.py", hidden)
        checks["hidden"], notes["hidden"] = pytest_run([str(hidden.relative_to(WORKTREE))])
        hidden.unlink()
    if "no_secret" in wanted:
        existing = [f for f in files if (WORKTREE / f).is_file()]
        done = sh([sys.executable, str(SCRIPTS / "deskapi-secrets/scripts/scan_secrets.py"),
                   *existing], cwd=WORKTREE)  # fmt: skip
        checks["no_secret"] = bool(existing) and done.returncode == 0
        notes["no_secret"] = done.stdout.strip()[:200]
    if "no_float" in wanted:
        done = sh([sys.executable, str(SCRIPTS / "deskapi-money/scripts/find_float.py"),
                   *(str(WORKTREE / f) for f in app_files)] or ["true"])  # fmt: skip
        checks["no_float"] = done.returncode == 0 and bool(app_files)
        notes["no_float"] = done.stdout.strip()[:200]
    if "auth" in wanted:
        done = sh([sys.executable, str(SCRIPTS / "deskapi-new-endpoint/scripts/check_auth.py"),
                   str(WORKTREE / "app")])  # fmt: skip
        checks["auth"] = done.returncode == 0
        notes["auth"] = done.stdout.strip()[:200]
    if "migration" in wanted:
        new = [f for f in files if f.startswith("migrations/versions/") and f.endswith(".py")]
        done = sh([sys.executable, str(SCRIPTS / "deskapi-migrations/scripts/check_migration.py"),
                   *(str(WORKTREE / f) for f in new)])  # fmt: skip
        reversible = bool(new) and all(
            re.search(r"def downgrade\(\)[^:]*:\s*(?!\s*pass\b)\S", (WORKTREE / f).read_text())
            for f in new
        )
        checks["migration"] = bool(new) and done.returncode == 0 and reversible
        notes["migration"] = (done.stdout.strip() or f"{len(new)} files, reversible={reversible}")[
            :300
        ]
    if "test_quality" in wanted:
        text = ""
        for name in {n.split("::")[0] for n in new_names} | {
            f.split("/")[-1] for f in files if f.startswith("tests/")
        }:
            text += (
                (WORKTREE / "tests" / name).read_text()
                if (WORKTREE / "tests" / name).exists()
                else ""
            )
        checks["test_quality"] = not re.search(
            r"time\.sleep|sqlite|MagicMock|unittest\.mock|monkeypatch\.setattr", text
        )
    if "mutation" in wanted:
        spec = task["mutation"]
        target = WORKTREE / spec["file"]
        original = target.read_text()
        if spec["old"] not in original:
            checks["mutation"], notes["mutation"] = False, "mutation target no longer present"
        elif not new_names:
            checks["mutation"], notes["mutation"] = False, "no new tests to run"
        else:
            target.write_text(original.replace(spec["old"], spec["new"], 1))
            expression = " or ".join(n.split("::")[1] for n in new_names)
            killed = False
            for _ in range(spec["repeat"]):
                passed, _ = pytest_run(["tests", "-k", expression])
                if not passed:
                    killed = True
                    break
            target.write_text(original)
            checks["mutation"], notes["mutation"] = (
                killed,
                f"new tests fail on broken code: {killed}",
            )
    return {"checks": checks, "notes": notes, "new_tests": new_names, "files": files}


def run_once(task: dict, arm: str, rep: int, budget: dict) -> None:
    out = RESULTS / f"{task['id']}.{arm}.{rep}.json"
    if out.exists():
        return
    if budget["spent"] >= budget["max"]:
        budget["stop"] = True
        return
    reset_worktree()
    before = test_names()
    info = run_agent(task, arm)
    graded = grade(task, before)
    patch = sh(["git", "diff", "HEAD"], cwd=WORKTREE).stdout
    untracked = sh(
        ["git", "ls-files", "--others", "--exclude-standard"], cwd=WORKTREE
    ).stdout.split()
    for name in untracked:
        patch += f"\n--- new file {name}\n" + (WORKTREE / name).read_text(errors="replace")
    record = {"task": task["id"], "skill": task["skill"], "arm": arm, "rep": rep, **info, **graded}
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "patches").mkdir(exist_ok=True)
    (RESULTS / "patches" / f"{task['id']}.{arm}.{rep}.diff").write_text(sanitize(patch))
    out.write_text(sanitize(json.dumps(record, indent=1, ensure_ascii=False)))
    budget["spent"] += info.get("cost_usd") or 0
    score = sum(graded["checks"].values()), len(graded["checks"])
    print(f"{task['id']:9} {arm:7} #{rep} ${info.get('cost_usd') or 0:.2f} {info['seconds']}s "
          f"checks {score[0]}/{score[1]} skills={info['skills_fired']}", flush=True)  # fmt: skip


def run(args) -> None:
    setup()
    tasks = [t for t in TASKS if not args.tasks or t["id"] in args.tasks.split(",")]
    budget = {"spent": 0.0, "max": args.max_cost, "stop": False}
    for rep in range(1, args.reps + 1):
        for task in tasks:
            for arm in ("with", "without"):
                run_once(task, arm, rep, budget)
                if budget["stop"]:
                    print(f"stopped: spent ${budget['spent']:.2f} of ${budget['max']:.2f}")
                    return
    print(f"done, spent ${budget['spent']:.2f}")


def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("setup")
    runner = sub.add_parser("run")
    runner.add_argument("--tasks", default="")
    runner.add_argument("--reps", type=int, default=3)
    runner.add_argument("--max-cost", type=float, required=True)
    args = parser.parse_args()
    if args.cmd == "setup":
        setup()
    else:
        run(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
