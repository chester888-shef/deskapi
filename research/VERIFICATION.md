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

## Не звірено
Context7, Slack, AWS, Git і Filesystem-сервери (назви пакетів і URL), рівні CLAUDE.md, розділ про skills, порівняння з Cursor/Codex,
і всі 5 експериментів (вони відтворювані локально, а не за документацією). Висновків про розбіжності в гайді ця звірка не виявила,
але вона вибіркова й частково спирається на перекази сторінок.
