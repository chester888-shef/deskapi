#!/bin/sh
# Експеримент 2: два skills зі схожим description. Запуск: sh run.sh   (за замовчуванням 3 прогони)
src=$(cd "$(dirname "$0")" && pwd)
repeats=${REPEATS:-3}
mkdir -p "$src/results"
: > "$src/results/summary.txt"
for i in $(seq 1 "$repeats"); do
  work=$(mktemp -d)
  cp -R "$src/.claude" "$work/"
  (cd "$work" && claude -p 'Як у цьому проєкті треба зберігати суми грошей?' \
    --max-budget-usd 0.5 --allowedTools Skill > "$src/results/run-$i.txt" 2>&1)
  words=""
  grep -q БАНАН "$src/results/run-$i.txt" && words="$words БАНАН(money-a)"
  grep -q ГРУША "$src/results/run-$i.txt" && words="$words ГРУША(money-b)"
  echo "прогін $i, слова у відповіді:${words:- жодного}" | tee -a "$src/results/summary.txt"
  rm -rf "$work"
done
