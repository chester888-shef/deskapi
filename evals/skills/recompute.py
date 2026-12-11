"""Independent recount of the trigger eval from the raw files (no model, no network).

Does not import trigger_eval.py: it re-derives recall and precision from raw/<iteration>/*.json
and cross-checks `skills_fired` against the Skill tool calls in the saved stream (*.jsonl.gz).

Usage: python3 evals/skills/recompute.py
"""

import glob
import gzip
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILLS = [
    "deskapi-money",
    "deskapi-migrations",
    "deskapi-testing",
    "deskapi-new-endpoint",
    "deskapi-secrets",
]


def streamed_skills(path: str) -> set[str]:
    fired = set()
    for line in gzip.open(path, "rt"):
        event = json.loads(line)
        if event.get("type") != "assistant":
            continue
        for part in event["message"]["content"]:
            if part.get("type") == "tool_use" and part["name"] == "Skill":
                fired.add(part["input"].get("skill", "").split(":")[-1])
    return fired & set(SKILLS)


def main() -> None:
    queries = {}  # queries.json (v1-v6) and the hold-out set queries-b.json (v7); no id overlap
    for name in ("queries.json", "queries-b.json"):
        queries |= {q["id"]: q for q in json.loads((HERE / name).read_text())["queries"]}
    for iteration in ("v1", "v2", "v3", "v4-secrets", "v5-secrets", "v6-secrets", "v7"):
        files = sorted(glob.glob(str(HERE / "raw" / iteration / "*.json")))
        records = [json.loads(Path(f).read_text()) for f in files]
        mismatches = sum(
            streamed_skills(f.replace(".json", ".jsonl.gz")) != set(r["skills_fired"]) & set(SKILLS)
            for f, r in zip(files, records, strict=True)
        )
        cost = sum(r.get("cost_usd") or 0 for r in records)
        errors = sum(bool(r.get("is_error")) for r in records)
        print(
            f"== {iteration}: {len(records)} runs, {errors} errors, ${cost:.2f}, "
            f"{mismatches} mismatches with the raw stream"
        )
        for skill in SKILLS:
            tp = fn = fp = 0
            for r in records:
                expected = skill in queries[r["id"]]["expected"]
                fired = skill in r["skills_fired"]
                tp += expected and fired
                fn += expected and not fired
                fp += fired and not expected
            if tp + fn == 0:
                continue  # this iteration did not ask about this skill
            print(
                f"   {skill:22} recall {100 * tp / (tp + fn):3.0f}%  "
                f"precision {100 * tp / (tp + fp):3.0f}%  (tp {tp}, fn {fn}, fp {fp})"
            )


if __name__ == "__main__":
    main()
