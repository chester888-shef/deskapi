import importlib.util
import json
from collections import Counter
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("trigger_eval", "evals/skills/trigger_eval.py")
te = importlib.util.module_from_spec(spec)
spec.loader.exec_module(te)

QUERIES = te.load_queries()


def stream(*events):
    return "\n".join(json.dumps(e) for e in events)


def test_parse_stream_finds_opened_skills():
    text = stream(
        {"type": "system", "subtype": "init", "model": "m", "claude_code_version": "1.2.3"},
        {"type": "assistant", "message": {"content": [{"type": "text", "text": "hi"}]}},
        {
            "type": "assistant",
            "message": {
                "content": [{"type": "tool_use", "name": "Skill", "input": {"skill": "a"}}]
            },
        },
        {
            "type": "assistant",
            "message": {
                "content": [{"type": "tool_use", "name": "Skill", "input": {"skill": "a"}}]
            },
        },
        {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Read"}]}},
        {"type": "result", "is_error": False, "total_cost_usd": 0.5, "usage": {"input_tokens": 3}},
    )
    parsed = te.parse_stream(text)
    assert parsed["skills_fired"] == ["a"]
    assert parsed["tools_used"] == ["Skill", "Skill", "Read"]
    assert (parsed["model"], parsed["input_tokens"], parsed["cost_usd"]) == ("m", 3, 0.5)


def test_parse_stream_ignores_garbage_and_missing_skill_name():
    assert te.parse_stream("not json\n{}")["skills_fired"] == []


def test_metrics_counts_recall_and_precision():
    queries = {
        "p1": {"expected": ["deskapi-money"]},
        "p2": {"expected": ["deskapi-money"]},
        "n1": {"expected": []},
        "n2": {"expected": []},
    }
    records = [
        {"id": "p1", "skills_fired": ["deskapi-money"]},
        {"id": "p2", "skills_fired": []},
        {"id": "n1", "skills_fired": ["deskapi-money"]},
        {"id": "n2", "skills_fired": []},
    ]
    money = te.metrics(records, queries)["deskapi-money"]
    assert (money["tp"], money["fn"], money["fp"], money["tn"]) == (1, 1, 1, 1)
    assert money["recall"] == 0.5 and money["precision"] == 0.5
    assert (money["missed"], money["extra"]) == (["p2"], ["n1"])


def test_metrics_precision_is_undefined_without_any_firing():
    assert (
        te.metrics([{"id": "n", "skills_fired": []}], {"n": {"expected": []}})["deskapi-money"][
            "precision"
        ]
        is None
    )


@pytest.mark.parametrize("skill", te.SKILLS)
def test_query_set_meets_the_assignment(skill):
    positives = [q for q in QUERIES.values() if skill in q["expected"]]
    negatives = [q for q in QUERIES.values() if skill not in q["expected"]]
    near_miss = [q for q in negatives if q["kind"] == "near_miss" and q["about"] == skill]
    assert len(positives) >= 15
    assert len(near_miss) >= 10


def test_query_ids_are_unique_and_skills_exist():
    ids = Counter(
        q["id"] for q in json.loads(Path("evals/skills/queries.json").read_text())["queries"]
    )
    assert max(ids.values()) == 1
    assert all(set(q["expected"]) <= set(te.SKILLS) for q in QUERIES.values())


def test_description_hash_is_stable():
    assert te.description_hash() == te.description_hash()


def test_limit_message_is_an_error_not_a_measurement():
    text = stream(
        {"type": "system", "subtype": "init", "model": "m"},
        {
            "type": "result",
            "is_error": True,
            "result": "You've hit your 5-hour limit · resets 4:50pm",
        },
    )
    parsed = te.parse_stream(text)
    assert parsed["skills_fired"] == []
    assert "hit your" in te.run_error(parsed)


def test_normal_answer_is_not_an_error():
    parsed = te.parse_stream(stream({"type": "result", "is_error": False, "result": "ok"}))
    assert te.run_error(parsed) is None


def test_budget_stops_on_limit_and_on_cost_cap():
    budget = te.Budget(max_cost=1.0)
    budget.add(0.4, None)
    assert not budget.stop.is_set()
    budget.add(0.7, None)
    assert budget.stop.is_set() and not budget.limit_hit
    limit = te.Budget()
    limit.add(0.0, "You've hit your 5-hour limit")
    assert limit.stop.is_set() and limit.limit_hit
