"""Turn a `claude -p --output-format stream-json --verbose` log (.jsonl or .jsonl.gz) into Markdown.

Usage: python3 scripts/stream_to_md.py docs/scenario-raw/issue-1.jsonl.gz > out.md
Every agent message and tool call is kept in order; a tool result is cut at LIMIT characters.
"""

import gzip
import json
import sys
from pathlib import Path

LIMIT = 2000


def lines(path: Path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def cut(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= LIMIT else text[:LIMIT] + f" ... [+{len(text) - LIMIT} chars]"


def result_text(content) -> str:
    if isinstance(content, list):
        return " ".join(part.get("text", json.dumps(part)) for part in content)
    return str(content)


def main(path: Path) -> None:
    number = 0
    names = {}
    for event in lines(path):
        kind = event.get("type")
        if kind == "assistant":
            for part in event["message"]["content"]:
                if part["type"] == "text" and part["text"].strip():
                    print(f"\n**Agent:** {part['text'].strip()}\n")
                elif part["type"] == "tool_use":
                    number += 1
                    names[part["id"]] = number
                    args = cut(json.dumps(part["input"], ensure_ascii=False))
                    print(f"{number}. `{part['name']}` `{args}`")
        elif kind == "user":
            for part in event["message"].get("content", []):
                if isinstance(part, dict) and part.get("type") == "tool_result":
                    mark = "ERROR " if part.get("is_error") else ""
                    print(f"   → {mark}{cut(result_text(part.get('content', '')))}\n")
        elif kind == "result":
            print(
                f"\n---\nResult: {event.get('subtype')}, turns {event.get('num_turns')}, "
                f"{event.get('duration_ms', 0) / 1000:.0f} s, ${event.get('total_cost_usd', 0):.2f}"
            )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
