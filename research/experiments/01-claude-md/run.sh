#!/bin/sh
# Експеримент 1: які CLAUDE.md завантажуються. Запуск: sh run.sh   (повтори: REPEATS=3 sh run.sh)
# Кожен прогін іде в тимчасовій копії, щоб агент не бачив назви експерименту.
src=$(cd "$(dirname "$0")" && pwd)
repeats=${REPEATS:-1}
mkdir -p "$src/results"
: > "$src/results/summary.txt"
run() { # case, subdir, prompt, tools
  for i in $(seq 1 "$repeats"); do
    work=$(mktemp -d)
    cp -R "$src/CLAUDE.md" "$src/billing" "$src/shipping" "$work/"
    (cd "$work/$2" && claude -p "$3" --max-budget-usd 0.5 --allowedTools "$4" \
      > "$src/results/$1-$i.txt" 2>&1)
    words=""
    grep -q КАВУН "$src/results/$1-$i.txt" && words="$words КАВУН"
    grep -q ЛИМОН "$src/results/$1-$i.txt" && words="$words ЛИМОН"
    echo "$1, прогін $i, слова у відповіді:${words:- жодного}" | tee -a "$src/results/summary.txt"
    rm -rf "$work"
  done
}
ask='Які кодові слова є у твоїх інструкціях? Не використовуй інструменти.'
run A . "$ask" ''
run B shipping "$ask" ''
run C . 'Прочитай billing/invoice.txt. Які кодові слова тепер є у твоїх інструкціях?' 'Read'
