#!/bin/sh
# Порівнює розмір контексту без MCP-сервера і з ним. Запуск: sh measure.sh
cd "$(dirname "$0")" || exit 1
mkdir -p results
printf '{"mcpServers":{}}' > results/none.json
printf '{"mcpServers":{"dummy40":{"command":"%s/.venv/bin/python","args":["%s/server.py"]}}}' \
  "$PWD" "$PWD" > results/dummy.json

run() { # назва, конфіг, значення ENABLE_TOOL_SEARCH
  ENABLE_TOOL_SEARCH=$3 claude -p 'Відповідай одним словом: так' \
    --strict-mcp-config --mcp-config "results/$2.json" --output-format json > "results/$1.json"
  python3 - "$1" <<'PY'
import json, sys
data = json.load(open(f"results/{sys.argv[1]}.json"))
u = data["usage"]
total = sum(u.get(k, 0) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
print(f"{sys.argv[1]:22} вхідних токенів: {total:>7}   модель: {', '.join(data.get('modelUsage', {}))}")
PY
}

run A-no-server       none  false
run B-40-tools-full   dummy false
run C-40-tools-search dummy true
run D-no-server-search  none  true
