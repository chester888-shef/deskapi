# Плагін `deskapi-toolkit` і маркетплейс (Block D.4)

Плагін — **єдине джерело** скілів, hooks і субагентів. У `.claude/` проєкту копій немає; там лишився
лише `settings.json` з `permissions.deny` (це політика проєкту, а не частина набору).

```
.claude-plugin/marketplace.json     каталог "deskapi" з одним плагіном
deskapi-plugin/
├── .claude-plugin/plugin.json      імʼя deskapi-toolkit, версія 0.1.0
├── skills/                         5 скілів (money, migrations, testing, new-endpoint, secrets)
├── agents/                         security-reviewer, migration-reviewer
├── hooks/hooks.json + *.py         guard, post-edit check, stop gate, readonly для ревʼюверів
└── .mcp.json                       підключення deskapi-mcp, токен зі ${DESKAPI_TOKEN}
```

## Встановлення
Потрібен Claude Code 2.1+ і, для MCP, змінна `DESKAPI_TOKEN` (токен ваш, у файли не пишеться).

```bash
claude plugin marketplace add <шлях-або-github-репозиторій-з-цим-каталогом> --scope local
claude plugin install deskapi-toolkit@deskapi --scope local
claude plugin list          # має показати deskapi-toolkit, enabled
```

`--scope local` пише в `.claude/settings.local.json`, який у `.gitignore`. Для локального каталогу
Claude Code записує **абсолютний шлях машини**, тому `--scope project` (комітований файл) для
локального шляху не використовуємо. Для команди правильно опублікувати каталог у git і додати його
за `owner/repo`: тоді шляху машини в налаштуваннях не буде.

Розробка плагіна без установки: `claude --plugin-dir ./deskapi-plugin`, зміни після `/reload-plugins`.

## Що змінилось порівняно з проєктними файлами
| Було | Стало | Чому |
|---|---|---|
| `python3 .claude/skills/...` у SKILL.md | `${CLAUDE_PLUGIN_ROOT}/skills/...` | плагін копіюють у інше місце |
| `${CLAUDE_PROJECT_DIR}/.claude/hooks/x.py` | `${CLAUDE_PLUGIN_ROOT}/hooks/x.py` | те саме |
| hook у frontmatter ревʼювера | hook у `hooks.json` з перевіркою `agent_type` | frontmatter hooks ігноруються для агентів плагіна |
| скіли `deskapi-money` | `deskapi-toolkit:deskapi-money` | плагін додає простір імен |

Два шляхи не можна плутати: `${CLAUDE_PLUGIN_ROOT}` — де лежить плагін (скрипти),
`$CLAUDE_PROJECT_DIR` — проєкт користувача (що перевіряємо). `run_changed_tests.py` знаходять
відносно `__file__` хука, а не відносно проєкту.

## Перевірено вживу (чистий проєкт, `--scope project`, ~$0.25)
- `claude plugin validate` для каталогу і плагіна: passed.
- Після установки видно 5 скілів `deskapi-toolkit:*` і 2 субагенти `deskapi-toolkit:*-reviewer`.
- Головний агент виконав `echo` без обмежень; ревʼювер: `git status` дозволено, `touch` заблоковано
  hook-ом плагіна, файл не створено.
- `${CLAUDE_PLUGIN_ROOT}` у тексті агента підставляється; ревʼювер запустив скрипти й знайшов `float`
  у грошах; сканер секретів також помітив шлях машини в `settings.json` (див. вище).

## Обмеження
- Hook ревʼюверів зареєстрований на всі виклики Bash, але діє лише за `agent_type`; це гарантує
  Claude Code, що передає поле тільки для субагентів (перевірено, `docs/subagents.md`).
- Оцінювач (`evals/skills/trigger_eval.py`) тепер запускається з `--plugin-dir` і прибирає префікс
  `deskapi-toolkit:`. Заміри v1 і v3 зроблено зі скілами рівня проєкту, тому з майбутніми замірами
  їх порівнюють з обережністю.
- Версію треба піднімати в `plugin.json` при зміні, інакше кеш клієнтів не оновиться.
