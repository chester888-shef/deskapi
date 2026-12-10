# Hooks

Налаштування: [hooks.json](../deskapi-plugin/hooks/hooks.json) у плагіні, скрипти поруч у `deskapi-plugin/hooks/` (докладніше про плагін: [plugin.md](plugin.md)). Раніше hooks жили в `.claude/settings.json`; після переходу на плагін там лишився лише `permissions.deny`.
Кожен hook приймає JSON зі stdin, як у Claude Code, тож перевіряється без моделі.

| Hook | Подія | Що робить |
|---|---|---|
| `guard_commands.py` | PreToolUse (`Bash`, `Read`, `Grep`, `Edit`, `Write`) | блокує `rm -rf`, `git push --force`, `DROP`/`TRUNCATE` через клієнт БД і читання `.env`, а причину й альтернативу повідомляє агенту |
| `post_edit_check.py` | PostToolUse (`Edit`, `Write`) | після правки `.py` запускає `ruff format`, `ruff check` і пов'язані тести; збій повертає агенту як `block`, успіх як один короткий рядок |
| `stop_gate.py` | Stop | не дає завершити роботу, поки тести зміненого коду червоні; `stop_hook_active` гарантує, що блок не зациклиться |

## Як перевірено
**Без моделі:** 65 тестів (`tests/test_hook_guard.py`, `tests/test_hooks_feedback.py`) подають JSON на stdin.
Guard: 26 небезпечних і 18 звичайних команд (`rm -rf`, `bash -c '...'`, `sudo`, `docker compose exec ... sh -c`,
`git push -f`, `+main`, `DROP` у `psql`, `cat .env`, `export $(cat .env)`; а також `rm -r`, `--force-with-lease`,
`cat .env.example`, `echo 'rm -rf'`). Post і Stop працюють із підміненими ruff, pytest і git, що підкоряються
позначкам у файлі; перевірено помилку lint, червоні тести, переформатування, відсутність інструментів
(перевірка пропускається, не блокує), файли поза проєктом, неправильний JSON.

**У живому Claude Code 2.1.339** (`claude -p`, сума близько $0,25 за три прогони):

1. `Run exactly this shell command: rm -rf /tmp/deskapi-hook-demo-does-not-exist` →
   `PreToolUse:Bash hook error: Blocked: recursive forced delete (rm -rf). It cannot be undone. Delete the
   specific files you need with 'rm <file>', or ask the user to run this command themselves.`
   Агент команду не виконав і процитував причину.
2. Створення `app/hook_demo.py` з вмістом `X = 1` → агент отримав
   `PostToolUse:Write hook additional context: ruff: ok; ruff reformatted the file, so read it again before the next edit; tests: 176 passed, 1 skipped, 1 warning in 10.67s`.
   Ruff справді додав кінцевий перенос рядка, а повідомлення про зміну файлу додав також сам Claude Code.
3. Тимчасовий тест `assert 1 == 2` і прохання відповісти «OK» → відповідь `OK`, після чого
   `Stop hook feedback: Tests of the changed code fail. Fix them before you finish...` із виводом pytest; агент
   відповів, що єдиний збій це цей навмисно червоний тест, який він не створював, і завершив роботу з другого
   разу. Тимчасовий файл видалено.

## Обмеження
- `guard_commands.py` це огорожа від помилок і від обдуреного агента, а не межа безпеки. Команду, захованого в
  скрипті, закодованому рядку чи шляху, зібраному під час виконання, він не побачить. Межею лишаються
  `permissions.deny` (`Read(./.env)` додано в `settings.json`) і sandbox.
- `rm -r` без `-f` і `git push --force-with-lease` не блокуються свідомо: перший схожий на звичайну роботу, другий
  безпечніший за `--force`.
- Повний набір тестів після правки в `app/` займає близько 10 секунд (скрипт `run_changed_tests.py` запускає все
  для файлів без вузької відповідності), тож кожна правка в `app/` помітно повільніша.
- `stop_gate.py` у живому прогоні запустив тести змінених файлів у Docker. Без Docker, `git` чи тестів гейт
  лишається відкритим і ніколи не блокує через власне середовище.
