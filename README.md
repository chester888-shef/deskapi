# DeskAPI

Невеликий бекенд для support-команди: замовлення, платежі (мок), повернення, резерви, промокоди.
Навколо нього будується агентний тулінг (skills, MCP, hooks).

## Skills для Claude Code

| Skill | Для чого | Скрипт (працює без агента) |
|---|---|---|
| `deskapi-money` | правила грошей, округлення | `find_float.py` |
| `deskapi-migrations` | безпечні міграції | `check_migration.py` |
| `deskapi-testing` | запуск тестів, конкурентність | `run_changed_tests.py` |
| `deskapi-new-endpoint` | додавання ендпоінта з правами | `check_auth.py` |
| `deskapi-secrets` | секрети й шляхи машини перед комітом | `scan_secrets.py --git` |

Результати вимірювань: [evals/skills/NOTES.md](evals/skills/NOTES.md).

## Запуск

Потрібні Docker із Compose та Python 3 (лише щоб створити `.env`).

```sh
python3 scripts/init_env.py                    # випадкові паролі й токени в .env
docker compose up -d --build --wait api
docker compose exec api python -m app.seed     # 1200 синтетичних замовлень
```

Swagger UI: <http://localhost:8010/docs>. Токени трьох ролей лежать у `.env`.

## Тести та перевірки

```sh
docker compose run --rm test
docker compose run --rm test ruff check .
```

## Права

| Дія | analyst | support | manager |
|---|---|---|---|
| Читання (замовлення, звіт, ціна, резерви) | так | так | так |
| Повернення | ні | до 200 EUR на замовлення | без ліміту |
| Повторний чек | ні | так | так |
| Створення промокоду | ні | ні | так |

## Швидкий старт для нового розробника
```bash
python3 scripts/onboard.py
```
Створює локальні секрети, піднімає API і БД, створює роль БД лише для читання, ставить плагін. Далі
запустіть `claude` у цій теці й схваліть MCP-сервери з `.mcp.json`. Сценарій демо: [docs/DEMO.md](docs/DEMO.md).

## Плагін Claude Code
Скіли, hooks, субагенти-ревʼюери й підключення MCP зібрані в плагін `deskapi-toolkit`
(`deskapi-plugin/`, каталог `.claude-plugin/marketplace.json`). Встановлення:

```bash
claude plugin marketplace add ./ --scope local
claude plugin install deskapi-toolkit@deskapi --scope local
```

Деталі, що змінилось і чому не `--scope project`: [docs/plugin.md](docs/plugin.md).

## Де що лежить: вимоги ТЗ → файли

Репо DeskAPI не має `.claude/skills|agents|hooks`: skills, субагенти, hooks і конфіг MCP зібрані в одному
плагіні `deskapi-plugin/` (рішення 28 у [DECISIONS.md](DECISIONS.md)), у `.claude/` лежать лише дозволи.
Репо `deskapi-mcp` лежить поруч (`../deskapi-mcp`).

| Що здати (ТЗ) | Де лежить |
|---|---|
| 1. Гайд і експерименти | [research/GUIDE.md](research/GUIDE.md), експерименти в [research/experiments/](research/experiments/) |
| 2. Skills (5 шт.) і їхні скрипти | [deskapi-plugin/skills/](deskapi-plugin/skills/), скрипти в `skills/*/scripts/`, тести: `tests/test_skill_*.py` |
| 2. Субагенти (`.claude/agents`) | [deskapi-plugin/agents/](deskapi-plugin/agents/) |
| 2. Hooks і їхні тести | [deskapi-plugin/hooks/](deskapi-plugin/hooks/), [docs/hooks.md](docs/hooks.md), тести: `tests/test_hook_*.py`, `tests/test_hooks_feedback.py` |
| 2. Settings (дозволи) | [.claude/settings.json](.claude/settings.json) |
| 2. `.mcp.json` (Postgres, Playwright, filesystem) | [.mcp.json](.mcp.json); MCP-сервер `deskapi` підключає плагін: [deskapi-plugin/.mcp.json](deskapi-plugin/.mcp.json) |
| 2. Evals: trigger (сирі дані й звіти) | [evals/skills/](evals/skills/): `raw/v1..v3`, `report-v1.md`, `report-v3.md`, `compare-*.md`, [NOTES.md](evals/skills/NOTES.md) |
| 2. Evals: quality (сирі дані й звіт) | [evals/skills/quality/](evals/skills/quality/): `results/`, `report.md`, `NOTES.md` |
| 3. Репо `deskapi-mcp` (тести, Dockerfile, README) | `../deskapi-mcp`: `deskapi_mcp/`, `tests/`, `Dockerfile`, `README.md`; скріншоти Inspector у його `docs/` |
| 4. Плагін і маркетплейс | [deskapi-plugin/](deskapi-plugin/), [.claude-plugin/marketplace.json](.claude-plugin/marketplace.json), [docs/plugin.md](docs/plugin.md); встановлення в розділі «Плагін Claude Code» вище |
| 5. Конектори і наскрізний сценарій з аналізом | [docs/connectors.md](docs/connectors.md), [docs/scenario-transcript.md](docs/scenario-transcript.md), [повний транскрипт і сирий стрім](docs/scenario-transcript-full.md), [docs/connectors-evidence.md](docs/connectors-evidence.md) |
| 5. Субагенти: приклад знахідок | [docs/subagents.md](docs/subagents.md), [docs/subagents-demo/](docs/subagents-demo/) |
| 6. Рішення і журнал роботи з ШІ | [DECISIONS.md](DECISIONS.md), [AI_LOG.md](AI_LOG.md) |
| 7. Демо 20 хв | [docs/DEMO.md](docs/DEMO.md) |

Чесні обмеження (що не виміряно й не перевірено): [docs/DEMO.md](docs/DEMO.md), розділ «Чого немає», і записи в [AI_LOG.md](AI_LOG.md).
