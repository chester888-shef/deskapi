#!/usr/bin/env python3
"""Build the quality-eval report from results/*.json.

python3 evals/skills/quality/report.py > evals/skills/quality/report.md
"""

import json
import statistics
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
RECORDS = [json.loads(p.read_text()) for p in sorted((HERE / "results").glob("*.json"))]


def mean(values):
    values = [v for v in values if v is not None]
    return statistics.mean(values) if values else float("nan")


def score(record) -> float:
    checks = record["checks"]
    return sum(checks.values()) / len(checks) if checks else float("nan")


def fired(record) -> bool:
    return bool(record["skills_fired"])


def main() -> None:
    by = defaultdict(list)
    for r in RECORDS:
        by[(r["skill"], r["task"], r["arm"])].append(r)

    print("# Quality eval: чи допомагає skill\n")
    print(f"Прогонів: {len(RECORDS)}. Чеклист по задачі: частка пройдених пунктів. "
          "У рядку «з skill» враховано лише прогони, де skill справді спрацював.\n")  # fmt: skip

    print("## По задачах\n")
    print(
        "| Skill | Задача | Прогонів з/без | Чеклист з | Чеклист без | Skill спрацював | Вартість з/без, $ | Час з/без, с |"
    )
    print("|---|---|---|---|---|---|---|---|")
    per_skill = defaultdict(lambda: {"with": [], "without": [], "with_all": [], "fired": 0, "n": 0})
    for (skill, task, arm), rows in sorted(by.items()):
        if arm != "with":
            continue
        with_rows = rows
        without_rows = by.get((skill, task, "without"), [])
        fired_count = sum(fired(r) for r in with_rows)
        used = [r for r in with_rows if fired(r)]
        per_skill[skill]["with"] += [score(r) for r in used]
        per_skill[skill]["without"] += [score(r) for r in without_rows]
        per_skill[skill]["with_all"] += [score(r) for r in with_rows]
        per_skill[skill]["fired"] += fired_count
        per_skill[skill]["n"] += len(with_rows)
        print(
            f"| {skill.removeprefix('deskapi-')} | {task} | {len(with_rows)}/{len(without_rows)} "
            f"| {mean([score(r) for r in used]):.0%} | {mean([score(r) for r in without_rows]):.0%} "
            f"| {fired_count}/{len(with_rows)} "
            f"| {mean([r['cost_usd'] for r in with_rows]):.2f}/{mean([r['cost_usd'] for r in without_rows]):.2f} "
            f"| {mean([r['seconds'] for r in with_rows]):.0f}/{mean([r['seconds'] for r in without_rows]):.0f} |"
        )

    print("\n## По skills\n")
    print("| Skill | Чеклист з skill | Чеклист без | Різниця |")
    print("|---|---|---|---|")
    for skill, data in sorted(per_skill.items()):
        a, b = mean(data["with"]), mean(data["without"])
        print(f"| {skill.removeprefix('deskapi-')} | {a:.0%} | {b:.0%} | {a - b:+.0%} |")

    print("\n## По skills: усі прогони «з» (незалежно від того, чи спрацював skill)\n")
    print("| Skill | Чеклист з (усі прогони) | Чеклист без | Різниця | Skill спрацював |")
    print("|---|---|---|---|---|")
    for skill, data in sorted(per_skill.items()):
        a, b = mean(data["with_all"]), mean(data["without"])
        print(f"| {skill.removeprefix('deskapi-')} | {a:.0%} | {b:.0%} | {a - b:+.0%} "
              f"| {data['fired']}/{data['n']} |")  # fmt: skip

    for skill, data in sorted(per_skill.items()):
        if data["fired"] * 2 < data["n"]:
            print(f"\n⚠ {skill.removeprefix('deskapi-')}: skill спрацював лише в {data['fired']} з "
                  f"{data['n']} прогонів «з», тож перша таблиця «По skills» для нього спирається на "
                  "ці прогони й нічого не доводить; дивіться таблицю з усіма прогонами.")  # fmt: skip

    print("\n## Окремі пункти чеклиста (скільки прогонів пройшли)\n")
    print("| Пункт | З skill | Без skill |")
    print("|---|---|---|")
    items = sorted({k for r in RECORDS for k in r["checks"]})
    for item in items:
        cells = []
        for arm in ("with", "without"):
            rows = [r for r in RECORDS if r["arm"] == arm and item in r["checks"]
                    and (arm == "without" or fired(r))]  # fmt: skip
            cells.append(f"{sum(r['checks'][item] for r in rows)}/{len(rows)}")
        print(f"| {item} | {cells[0]} | {cells[1]} |")

    print("\n## Токени й вартість (середнє на прогін)\n")
    print("| Гілка | Вартість, $ | Вихідні токени | Читання кешу | Ходів |")
    print("|---|---|---|---|---|")
    for arm in ("with", "without"):
        rows = [r for r in RECORDS if r["arm"] == arm]
        print(f"| {arm} | {mean([r['cost_usd'] for r in rows]):.3f} | {mean([r['output_tokens'] for r in rows]):.0f} "
              f"| {mean([r['cache_read'] for r in rows]):.0f} | {mean([r['turns'] for r in rows]):.1f} |")  # fmt: skip

    skipped = [r for r in RECORDS if r["arm"] == "with" and not fired(r)]
    print(f"\n«З skill» без спрацювання skill: {len(skipped)} прогонів із "
          f"{sum(r['arm'] == 'with' for r in RECORDS)} (у таблиці вище вони виключені).")  # fmt: skip
    bad = [r for r in RECORDS if r.get("timed_out") or r.get("is_error")]
    print(f"Прогонів з помилкою або тайм-аутом: {len(bad)}.")


if __name__ == "__main__":
    main()
