#!/usr/bin/env python3
"""Trigger eval for DeskAPI skills: does the right skill fire for a request?

  python3 evals/skills/trigger_eval.py run    --iteration v1 [--repeats 3] [--workers 4] [--limit N]
  python3 evals/skills/trigger_eval.py report --iteration v1
  python3 evals/skills/trigger_eval.py revalidate --iteration v1   # re-check saved logs
  python3 evals/skills/trigger_eval.py run --iteration v2 --repeats 1 --ids-from v1 --max-cost 4
  python3 evals/skills/trigger_eval.py compare --base v1 --new v2

Every run is a fresh `claude -p` session. Results are saved one file per run in
evals/skills/raw/<iteration>/, so a stopped run continues where it stopped (finished runs are
skipped, failed ones are repeated). A raw stream-json log of each run is saved next to it.
"""

import argparse
import datetime
import gzip
import hashlib
import json
import re
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SKILLS = [
    "deskapi-money",
    "deskapi-migrations",
    "deskapi-testing",
    "deskapi-new-endpoint",
    "deskapi-secrets",
]
# Query text is sent as is: any hint such as "only explain" makes the agent skip tools and skills.
# Nothing can change because editing and shell tools are denied below.
DENIED_TOOLS = "Edit Write NotebookEdit Bash mcp__*"
# No MCP servers at all: connected services of the person running the eval must stay untouched.
NO_MCP = '{"mcpServers":{}}'
MIN_RECALL, MIN_PRECISION = 0.80, 0.90
# An answer like "You've hit your 5-hour limit" is not a measurement and must never be counted.
LIMIT_TEXT = re.compile(r"hit your .*limit|usage limit|rate limit|overloaded", re.I)


def parse_stream(text: str) -> dict:
    """Extract from a stream-json log which skills were opened and run statistics."""
    fired: list[str] = []
    tools: list[str] = []
    info: dict = {}
    for line in text.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        kind = event.get("type")
        if kind == "system" and event.get("subtype") == "init":
            info["model"] = event.get("model")
            info["claude_code_version"] = event.get("claude_code_version")
        elif kind == "assistant":
            for block in event.get("message", {}).get("content", []):
                if block.get("type") != "tool_use":
                    continue
                tools.append(block.get("name"))
                if block.get("name") == "Skill":
                    name = (block.get("input") or {}).get("skill")
                    name = name.split(":")[-1] if name else name  # `plugin:skill` -> `skill`
                    if name and name not in fired:
                        fired.append(name)
        elif kind == "result":
            usage = event.get("usage") or {}
            info.update(
                is_error=bool(event.get("is_error")),
                result_text=(event.get("result") or "")[:200],
                num_turns=event.get("num_turns"),
                duration_ms=event.get("duration_ms"),
                cost_usd=event.get("total_cost_usd"),
                input_tokens=sum(
                    usage.get(k, 0)
                    for k in (
                        "input_tokens",
                        "cache_creation_input_tokens",
                        "cache_read_input_tokens",
                    )
                ),
                output_tokens=usage.get("output_tokens"),
            )
    return {"skills_fired": fired, "tools_used": tools, **info}


def run_error(parsed: dict) -> str | None:
    """Why a run is not a valid measurement (limit hit, API error), or None."""
    text = parsed.get("result_text") or ""
    if parsed.get("is_error") or LIMIT_TEXT.search(text):
        return text or "run reported an error"
    return None


class Budget:
    """Shared stop signal: set when the usage limit is hit or the cost cap is reached."""

    def __init__(self, max_cost: float = 0.0):
        self.max_cost = max_cost
        self.spent = 0.0
        self.stop = threading.Event()
        self.limit_hit = False
        self._lock = threading.Lock()

    def add(self, cost: float | None, error: str | None) -> None:
        with self._lock:
            self.spent += cost or 0.0
            if error and LIMIT_TEXT.search(error):
                self.limit_hit = True
                self.stop.set()
            elif self.max_cost and self.spent >= self.max_cost:
                self.stop.set()


def description_hash() -> str:
    """Fingerprint of the four SKILL.md headers, so a run is tied to the descriptions it tested."""
    digest = hashlib.sha256()
    for skill in SKILLS:
        text = (ROOT / "deskapi-plugin/skills" / skill / "SKILL.md").read_text(encoding="utf-8")
        digest.update(text.split("---")[1].encode())
    return digest.hexdigest()[:12]


def metrics(
    records: list[dict], queries: dict[str, dict], lenient: bool = False
) -> dict[str, dict]:
    """Per skill: counts, recall, precision and the queries that went wrong.

    lenient=True ignores a firing that the query lists in "also_ok" (second area of the task).
    """
    result = {}
    for skill in SKILLS:
        tp = fn = fp = tn = 0
        missed, extra = [], []
        for record in records:
            expected = skill in queries[record["id"]]["expected"]
            fired = skill in record["skills_fired"]
            if expected and fired:
                tp += 1
            elif expected:
                fn += 1
                missed.append(record["id"])
            elif fired:
                if lenient and skill in queries[record["id"]].get("also_ok", []):
                    continue
                fp += 1
                extra.append(record["id"])
            else:
                tn += 1
        result[skill] = {
            "tp": tp,
            "fn": fn,
            "fp": fp,
            "tn": tn,
            "recall": tp / (tp + fn) if tp + fn else None,
            "precision": tp / (tp + fp) if tp + fp else None,
            "missed": sorted(set(missed)),
            "extra": sorted(set(extra)),
        }
    return result


_LOCAL = [
    (re.compile(r"/private/tmp/claude-\d+/[A-Za-z0-9_./-]*"), "<tmp>"),
    (re.compile(r"-Users-[A-Za-z0-9._]+-[A-Za-z0-9_.-]*"), "<home-encoded>"),
    (re.compile(r"/Users/[A-Za-z0-9._-]+(?:/[A-Za-z0-9_./-]*)?"), "<home>"),
]


def sanitize(text: str) -> str:
    """Raw logs must not carry this machine: its paths and the values of the local .env."""
    text = text.replace(str(ROOT), "<repo>")
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            value = line.partition("=")[2].strip()
            if "=" in line and not line.startswith("#") and len(value) >= 8:
                text = text.replace(value, "<redacted>")
    for pattern, replacement in _LOCAL:
        text = pattern.sub(replacement, text)
    # Agents sometimes grep for the user's own name: patterns kept in an untracked local file.
    private = HERE / ".private-tokens"
    if private.exists():
        for line in private.read_text().splitlines():
            if line.strip() and not line.startswith("#"):
                text = re.sub(line.strip(), "<private>", text)
    return text


def command_sanitize(args) -> int:
    changed = 0
    for path in sorted((HERE / "raw" / args.iteration).iterdir()):
        if path.suffix == ".gz":
            before = gzip.decompress(path.read_bytes()).decode()
            after = sanitize(before)
            if after != before:
                path.write_bytes(gzip.compress(after.encode(), mtime=0))
                changed += 1
        elif path.suffix == ".json":
            before = path.read_text()
            after = sanitize(before)
            if after != before:
                path.write_text(after)
                changed += 1
    print(f"sanitized {changed} files in raw/{args.iteration}")
    return 0


QUERIES_FILE = "queries.json"  # `--queries FILE` (before the command): another set in this folder


def load_queries() -> dict[str, dict]:
    data = json.loads((HERE / QUERIES_FILE).read_text(encoding="utf-8"))
    return {q["id"]: q for q in data["queries"]}


def run_one(
    query: dict,
    repeat: int,
    directory: Path,
    digest: str,
    iteration: str,
    options: list[str],
    budget: Budget,
) -> dict | None:
    if budget.stop.is_set():
        return None  # not started: the limit was hit or the cost cap reached
    command = [
        "claude", "-p", query["text"],
        "--allowedTools", "Skill,Read",
        "--setting-sources", "project",  # a locally enabled copy of the plugin must not load twice
        "--plugin-dir", str(ROOT / "deskapi-plugin"),
        "--disallowedTools", DENIED_TOOLS,
        "--strict-mcp-config", "--mcp-config", NO_MCP,
        "--output-format", "stream-json", "--verbose",
        "--no-session-persistence",
        *options,
    ]  # fmt: skip
    started = datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds")
    try:
        done = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=240)
        stream, error = done.stdout, (done.stderr.strip()[:300] if done.returncode else None)
    except subprocess.TimeoutExpired:
        stream, error = "", "timeout after 240 s"
    record = {
        "id": query["id"],
        "repeat": repeat,
        "iteration": iteration,
        "description_hash": digest,
        "options": options,
        "started_at": started,
        **parse_stream(stream),
    }
    error = error or run_error(record)
    if error or "model" not in record:
        record["error"] = error or "no output"
    budget.add(record.get("cost_usd"), record.get("error"))
    name = f"{query['id']}.{repeat}"
    (directory / f"{name}.jsonl.gz").write_bytes(gzip.compress(sanitize(stream).encode(), mtime=0))
    (directory / f"{name}.json").write_text(
        sanitize(json.dumps(record, ensure_ascii=False, indent=1))
    )
    return record


def command_run(args) -> int:
    queries = load_queries()
    directory = HERE / "raw" / args.iteration
    directory.mkdir(parents=True, exist_ok=True)
    digest = description_hash()
    todo = []
    for query in queries.values():
        for repeat in range(1, args.repeats + 1):
            path = directory / f"{query['id']}.{repeat}.json"
            if path.exists() and "error" not in json.loads(path.read_text()):
                continue
            todo.append((query, repeat))
    if args.only:
        todo = [t for t in todo if t[0]["id"].startswith(tuple(args.only.split(",")))]
    if args.ids_from:
        wrong = wrong_query_ids(args.ids_from, queries)
        todo = [t for t in todo if t[0]["id"] in wrong]
    todo = todo[: args.limit] if args.limit else todo
    print(f"iteration {args.iteration}: {len(todo)} runs to do, descriptions {digest}", flush=True)

    failures = skipped = 0
    budget = Budget(args.max_cost)
    options = []
    if args.model:
        options += ["--model", args.model]
    if args.effort:
        options += ["--effort", args.effort]
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [
            pool.submit(run_one, q, r, directory, digest, args.iteration, options, budget)
            for q, r in todo
        ]
        for number, future in enumerate(as_completed(futures), 1):
            record = future.result()
            if record is None:
                skipped += 1
                continue
            failures += "error" in record
            fired = record["skills_fired"] or "-"
            note = f"  ERROR {record['error']}" if "error" in record else ""
            print(
                f"[{number}/{len(todo)}] {record['id']}.{record['repeat']}: {fired}{note}",
                flush=True,
            )
    print(f"spent ${budget.spent:.2f}; failed runs: {failures}; not started: {skipped}")
    if budget.limit_hit:
        print("STOPPED: usage limit reached. Run the same command later to continue.")
        return 3
    if budget.stop.is_set():
        print("STOPPED: cost cap reached. Run the same command again to continue.")
        return 0
    return 1 if failures else 0


def wrong_query_ids(iteration: str, queries: dict[str, dict]) -> set[str]:
    """Queries where at least one valid run of the iteration fired a wrong set of skills."""
    wrong = set()
    for path in (HERE / "raw" / iteration).glob("*.json"):
        record = json.loads(path.read_text())
        if "error" not in record and set(record["skills_fired"]) != set(
            queries[record["id"]]["expected"]
        ):
            wrong.add(record["id"])
    return wrong


def command_compare(args) -> int:
    """Per query: share of correct runs in the base iteration versus the new one."""
    queries = load_queries()
    share = {}
    for name in (args.base, args.new):
        counts: dict[str, list[int]] = {}
        for path in (HERE / "raw" / name).glob("*.json"):
            record = json.loads(path.read_text())
            if "error" in record:
                continue
            ok = set(record["skills_fired"]) == set(queries[record["id"]]["expected"])
            counts.setdefault(record["id"], []).append(int(ok))
        share[name] = counts
    lines = [f"| Query | {args.base} correct | {args.new} correct |", "|---|---|---|"]
    better = worse = 0
    for qid in sorted(share[args.new]):
        old, new = share[args.base].get(qid, []), share[args.new][qid]
        old_rate, new_rate = sum(old) / len(old), sum(new) / len(new)
        better += new_rate > old_rate
        worse += new_rate < old_rate
        lines.append(f"| {qid} | {sum(old)}/{len(old)} | {sum(new)}/{len(new)} |")
    lines += [
        "",
        f"Better: {better}, worse: {worse}, same: {len(share[args.new]) - better - worse}",
    ]
    text = "\n".join(lines) + "\n"
    (HERE / f"compare-{args.base}-{args.new}.md").write_text(text, encoding="utf-8")
    print(text)
    return 0


def command_revalidate(args) -> int:
    """Re-check saved raw logs with the current rules and mark invalid runs as failed."""
    marked = 0
    for path in sorted((HERE / "raw" / args.iteration).glob("*.json")):
        record = json.loads(path.read_text())
        log = path.with_name(path.name.removesuffix(".json") + ".jsonl.gz")
        error = run_error(parse_stream(gzip.decompress(log.read_bytes()).decode()))
        if error and "error" not in record:
            record["error"] = error
            path.write_text(json.dumps(record, ensure_ascii=False, indent=1))
            marked += 1
    print(f"marked as failed: {marked}")
    return 0


def pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.0%}"


def command_report(args) -> int:
    queries = load_queries()
    directory = HERE / "raw" / args.iteration
    records = [json.loads(p.read_text()) for p in sorted(directory.glob("*.json"))]
    if args.only:  # comma-separated id prefixes: judge only a subset of the queries
        prefixes = tuple(args.only.split(","))
        queries = {k: v for k, v in queries.items() if k.startswith(prefixes)}
        records = [r for r in records if r["id"] in queries]
    good = [r for r in records if "error" not in r]
    if not good:
        print("no finished runs", file=sys.stderr)
        return 2
    table = metrics(good, queries)
    lenient = metrics(good, queries, lenient=True)
    models = sorted({r.get("model") or "?" for r in good})
    versions = sorted({r.get("claude_code_version") or "?" for r in good})
    hashes = sorted({r["description_hash"] for r in good})
    dates = sorted(r["started_at"][:10] for r in good)
    cost = sum(r.get("cost_usd") or 0 for r in good)
    expected = len(queries) * args.repeats
    lines = (
        [
            f"# Trigger eval, iteration {args.iteration}",
            "",
            f"- Model: {', '.join(models)}; Claude Code: {', '.join(versions)}",
            f"- Options: {sorted({' '.join(r.get('options', [])) or 'default' for r in good})}",
            f"- Dates: {dates[0]} .. {dates[-1]}; descriptions fingerprint: {', '.join(hashes)}",
            f"- Runs: {len(good)} valid of {expected} expected, {len(records) - len(good)} failed; "
            f"cost ${cost:.2f}",
        ]
        + (
            [f"- **INCOMPLETE: {expected - len(good)} runs missing, numbers are provisional**"]
            if len(good) < expected
            else []
        )
        + [
            "",
            "| Skill | Fired as expected | Missed | False fires | Recall (goal 80%) "
            "| Precision strict (goal 90%) | Precision lenient |",
            "|---|---|---|---|---|---|---|",
        ]
    )
    for skill, m in table.items():
        ok = (
            m["recall"] is not None and m["recall"] >= MIN_RECALL
            and m["precision"] is not None and m["precision"] >= MIN_PRECISION
        )  # fmt: skip
        soft = lenient[skill]
        soft_ok = (
            soft["recall"] is not None and soft["recall"] >= MIN_RECALL
            and soft["precision"] is not None and soft["precision"] >= MIN_PRECISION
        )  # fmt: skip
        lines.append(
            f"| {skill} | {m['tp']} | {m['fn']} | {m['fp']} | {pct(m['recall'])} | "
            f"{pct(m['precision'])} {'✅' if ok else '❌'} | "
            f"{pct(soft['precision'])} {'✅' if soft_ok else '❌'} |"
        )
    lines += ["", "## Queries that went wrong", ""]
    for skill, m in table.items():
        soft = lenient[skill]["extra"]
        lines.append(
            f"- **{skill}**: missed {m['missed'] or '-'}; false fires {m['extra'] or '-'}; "
            f"after also_ok {soft or '-'}"
        )
    text = "\n".join(lines) + "\n"
    (HERE / f"report-{args.iteration}.md").write_text(text, encoding="utf-8")
    print(text)
    return 0


def main(argv: list[str]) -> int:
    global QUERIES_FILE
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--queries", default=QUERIES_FILE, help="query set file in evals/skills/")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run")
    run.add_argument("--iteration", required=True)
    run.add_argument("--repeats", type=int, default=3)
    run.add_argument("--workers", type=int, default=4)
    run.add_argument("--limit", type=int, default=0, help="only the first N runs (smoke test)")
    run.add_argument("--model", default="", help="e.g. haiku, sonnet; default: your setting")
    run.add_argument("--effort", default="", help="low, medium, high, xhigh, max")
    run.add_argument("--max-cost", type=float, default=0.0, help="stop starting runs after USD")
    run.add_argument(
        "--ids-from", default="", help="only queries that went wrong in this iteration"
    )
    run.add_argument("--only", default="", help="only queries whose id starts with this")
    compare = sub.add_parser("compare")
    compare.add_argument("--base", required=True)
    compare.add_argument("--new", required=True)
    revalidate = sub.add_parser("revalidate")
    revalidate.add_argument("--iteration", required=True)
    clean = sub.add_parser("sanitize")
    clean.add_argument("--iteration", required=True)
    report = sub.add_parser("report")
    report.add_argument("--iteration", required=True)
    report.add_argument("--repeats", type=int, default=3)
    report.add_argument("--only", help="comma-separated query id prefixes to include")
    args = parser.parse_args(argv)
    QUERIES_FILE = Path(args.queries).name  # a bare file name: the set must live in this folder
    commands = {
        "run": command_run,
        "report": command_report,
        "sanitize": command_sanitize,
        "revalidate": command_revalidate,
        "compare": command_compare,
    }
    return commands[args.command](args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
