# Вибіркова звірка гайда з документацією

Дата: 2026-12-10. Спосіб: сторінки відкрито через web-fetch (модель haiku), відповіді порівняно з тим, що написано в
[GUIDE.md](GUIDE.md). «Дослівно» означає цитату зі сторінки; «переказ» означає, що відповідь узято зі стислого переказу сторінки,
а не з тексту, і її варто перевірити очима. Звірено вибірково (9 тверджень), не весь гайд.

| # | Твердження гайда | Джерело | Результат |
|---|---|---|---|
| 1 | Синтаксис `claude mcp add` для stdio і `--transport http --header` | code.claude.com/docs/en/mcp | Підтверджено дослівно. Типовий `--scope local`, сховища local/user = `~/.claude.json`, project = `.mcp.json`: переказ |
| 2 | Сервери з `.mcp.json` потребують схвалення в інтерактивній сесії; у `claude -p` вантажаться без запиту; працює `${VAR}` і `${VAR:-default}` | там само | Інтерактивне схвалення й `${VAR}`/`${VAR:-default}`: дослівно. Поведінка `claude -p`: переказ (на ділі збігається з нашим прогоном) |
| 3 | Порядок settings: managed, CLI, local, project, user | code.claude.com/docs/en/settings | Підтверджено дослівно |
| 4 | Авторизація MCP за OAuth 2.1, токен не в URL | modelcontextprotocol.io/specification/2026-07-28/basic/authorization | Підтверджено дослівно (`MUST NOT` у query string, `Authorization: Bearer`). Уточнення: посилання йде на чернетку IETF (`oauth-v2-1-13`), не на RFC |
| 5 | Playwright: `claude mcp add playwright npx @playwright/mcp@latest`, `browser_run_code_unsafe`, `--isolated` | github.com/microsoft/playwright-mcp | Команда й `--isolated`: дослівно. Назва `browser_run_code_unsafe`: переказ, перейменування не помічено |
| 6 | Postgres MCP Pro: `uvx postgres-mcp --access-mode=restricted`, `DATABASE_URI` | github.com/crystaldba/postgres-mcp | Підтверджено дослівно |
| 7 | Sentry: `https://mcp.sentry.dev/mcp/<org>/<project>`, HTTP, OAuth | mcp.sentry.dev | Підтверджено дослівно (також є варіант лише з `<org>`) |
| 8 | Atlassian: `https://mcp.atlassian.com/v2/mcp`, OAuth 2.1 або API-токен | support.atlassian.com (Rovo MCP) | `v2/mcp` підтверджено. Увага: кнопка встановлення для Cursor на тій самій сторінці досі кодує `v1/mcp`; сторінка пише, що v1 перейде на v2 tools 2027-03-01. API-токен: «optional» |
| 9 | GitHub: `https://api.githubcopilot.com/mcp/readonly`, образ `ghcr.io/github/github-mcp-server` з `--read-only` | github.com/github/github-mcp-server | URL (у `docs/remote-server.md`, не в README), образ і прапорець: дослівно. Приклад `docker run ... --read-only` не бачили |

## Друга звірка (2026-12-11): решта гайда

Спосіб той самий (web-fetch, haiku). Що виявилось і що виправлено в [GUIDE.md](GUIDE.md):

| Твердження | Результат |
|---|---|
| Рівні CLAUDE.md (managed на macOS, user, project, `CLAUDE.local.md`, вкладений) | Підтверджено дослівно (memory). Вкладений завантажується, коли агент читає/пише файл у тій теці |
| Де лежать skills | **Помилка в гайді, виправлено:** особистий `~/.claude/skills/<name>/SKILL.md`, проєктний `.claude/skills/<name>/SKILL.md` (раніше було `~/deskapi-plugin/...`). Plugin: `/plugin-name:skill-name` і пріоритет «enterprise > personal > project»: дослівно |
| `disable-model-invocation`, ліміт 500 рядків | Лише з переказу сторінки (дослівної цитати немає) |
| Filesystem і Git (команди) | Пакети й прапорці `--repository` підтверджено лише в прикладах JSON-конфігів, не як рядок команди; застереження «educational, not production-ready»: дослівно |
| Context7 | URL підтверджено. **Виправлено:** ключ «рекомендований для вищих лімітів», а не «необов'язковий» (слова optional на сторінці немає) |
| Slack | URL, OAuth, застосунок із фіксованим app ID: дослівно. Додатково: лише Marketplace/internal-застосунки, без SSE і DCR |
| AWS | `uvx awslabs.aws-documentation-mcp-server@latest` є лише в закодованих посиланнях встановлення. **Виправлено:** `AWS_PROFILE` не потрібен серверу документації; сторінка вказує наступника (Agent Toolkit for AWS) |
| Codex: `AGENTS.md`, `.agents/skills`, `config.toml`, режими sandbox | `AGENTS.md`: дослівно; `.agents/skills`, `config.toml`: переказ. Назви режимів sandbox на двох сторінках різні, актуальну не з'ясовано |
| Gemini CLI: `GEMINI.md`, `.gemini/skills/`, `settings.json` для MCP | **Не підтверджено** (сторінка конфігурації дала 404). Лише `context.fileName` для `AGENTS.md` у `.gemini/settings.json`: за agents.md. У гайді позначено |
| agents.md | Cursor, Codex, Gemini CLI у списку є; Claude Code у списку немає |

## Не звірено
Cursor (підсторінки), Gemini CLI (джерела не відкрились), повний текст сторінки skills (сторінка обрізана), ознаки «Hooks/Subagents/Plugins» у таблиці порівняння,
і всі 5 експериментів (вони відтворювані локально, а не за документацією). Перша звірка розбіжностей не виявила, друга знайшла три (шлях skills, ключ Context7, `AWS_PROFILE`) і позначила непідтверджене про Gemini.
Обидві вибіркові й частково спираються на перекази сторінок.
