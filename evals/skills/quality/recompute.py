"""Independent recount of the quality eval from results/*.json (no model, no network).

Does not import report.py. It recomputes, from the stored per-run checks: checklist share per skill
with and without the skill, mean cost and turns, and how many runs were re-graded afterwards.
It trusts the stored `checks`; it does not re-run the hidden tests.

Usage: python3 evals/skills/quality/recompute.py
"""

import glob
import json
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main() -> None:
    runs = [
        json.loads(Path(f).read_text()) for f in sorted(glob.glob(str(HERE / "results" / "*.json")))
    ]
    runs = [r for r in runs if "arm" in r]
    print(
        f"runs: {len(runs)}, errors or timeouts: {sum(bool(r['is_error'] or r['timed_out']) for r in runs)}, "
        f"with skill not fired: {sum(r['arm'] == 'with' and not r['skills_fired'] for r in runs)}, "
        f"re-graded after the run: {sum(bool(r.get('regraded')) for r in runs)}"
    )
    for skill in sorted({r["skill"] for r in runs}):
        cells = {}
        for arm in ("with", "without"):
            scores = [
                sum(r["checks"].values()) / len(r["checks"])
                for r in runs
                if r["skill"] == skill and r["arm"] == arm
            ]
            cells[arm] = statistics.mean(scores)
        print(
            f"  {skill:22} with {cells['with']:.0%}  without {cells['without']:.0%}  "
            f"diff {cells['with'] - cells['without']:+.0%}"
        )
    for field in ("cost_usd", "turns", "output_tokens"):
        mean = {
            arm: statistics.mean(r[field] for r in runs if r["arm"] == arm)
            for arm in ("with", "without")
        }
        print(
            f"  mean {field:14} with {mean['with']:.3f}  without {mean['without']:.3f}  "
            f"({mean['with'] / mean['without'] - 1:+.0%})"
        )
    total = {
        arm: sum(r["cost_usd"] for r in runs if r["arm"] == arm) for arm in ("with", "without")
    }
    print(
        f"  total cost: with ${total['with']:.2f} + without ${total['without']:.2f} = ${sum(total.values()):.2f}"
    )


if __name__ == "__main__":
    main()
