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

