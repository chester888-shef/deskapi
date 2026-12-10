# Готові MCP-конектори в DeskAPI (Block D.1)

Конфіг: [`.mcp.json`](../.mcp.json) у корені, обмеження: `permissions.deny` у
[`.claude/settings.json`](../.claude/settings.json). Усе безкоштовне й локальне. Перший запуск у проєкті
Claude Code просить схвалити сервери з `.mcp.json`: це рішення людини, його не обходимо.

Принцип: **гарантія стоїть там, де лежать дані**, а не в посереднику. Для кожного конектора нижче
вказано, на якому рівні стоїть обмеження і наскільки йому можна довіряти.

| Конектор | Що дає в DeskAPI | Рівень гарантії |
|---|---|---|
| Postgres (`crystaldba/postgres-mcp`) | читати схему й дані, `EXPLAIN` | **БД**: роль `deskapi_ro` (сильна) + `--access-mode=restricted` (допоміжна) |
| Playwright (`@playwright/mcp`) | відкрити Swagger UI й перевірити його | прапорці конектора + `deny` на небезпечні tools (середня) |
| Filesystem (`server-filesystem`) | читати тікети в `issues/` | дозволена тека + `deny` на tools запису (середня) |

## 1. Postgres, лише читання
**Конфіг:** `docker run -i --rm -e DATABASE_URI crystaldba/postgres-mcp --access-mode=restricted`, а
`DATABASE_URI` будується зі змінної середовища `POSTGRES_RO_PASSWORD` (пароль у `.env`, не в репозиторії).
Роль створює `python3 scripts/create_readonly_role.py`.

**Мінімальні права (роль `deskapi_ro`):**
- лише `SELECT`, 5 підключень, `statement_timeout` 10 с, `default_transaction_read_only = on`;
- таблиці `order_items, payments, refunds, promo_codes, reservations, audit_log` і безпечні колонки `orders`;
- **немає**: `users` (хеші токенів), `alembic_version`, а в `orders` колонок `customer_email`,
  `customer_name`, `customer_comment` (персональні дані й текст із ін'єкціями).

**Агенту можна:** дивитись схему, читати суми, аудит і повернення, будувати `EXPLAIN`.
**Не можна:** писати, змінювати схему, читати дані клієнтів і токени.

**Перевірено** (`docs/connectors-evidence.md`): `UPDATE/DELETE/DROP/CREATE` від імені ролі відхилено,
лічильники до й після однакові. Режим сесії роль може вимкнути сама (`SET ...=off`), тому справжня межа
це відсутні права: після вимкнення `UPDATE` дає `permission denied`. Write-доступ агенту не даємо.

**Ризики:** ін'єкція через текст у рядках таблиць (закрито для коментарів прав доступу, але не для
інших текстових полів); витік через результати запитів; важкий запит (закрито `statement_timeout`).

## 2. Playwright, лише локальні адреси
**Конфіг:** `npx -y @playwright/mcp@0.0.86 --isolated --headless --allowed-origins "http://localhost:8010;http://127.0.0.1:8010"`.
Версію зафіксовано, щоб оновлення не змінило поведінку.

**Мінімальні права:** окремий тимчасовий профіль браузера (`--isolated`, без cookie й паролів користувача),
дозволені лише адреси локального DeskAPI. У `deny`: `browser_run_code_unsafe` (виконання коду),
`browser_evaluate` (довільний JavaScript), `browser_file_upload`.

**Агенту можна:** відкрити `/docs`, зробити знімок сторінки й скріншот, натиснути "Try it out".
**Не можна:** відкривати зовнішні сайти, виконувати код, вантажити файли.

**Обмеження:** `--allowed-origins` це фільтр самого конектора, а не межа безпеки, і він **не діє на
редіректи** (так написано в довідці `@playwright/mcp@0.0.86 --help` і в його README: "Playwright MCP is
not a security boundary"). Сильніша гарантія була б у мережі: контейнер без виходу назовні.
Ризик: ін'єкція з тексту сторінки. На нашій сторінці Swagger текст пише наш код, тому ризик малий.

## 3. Filesystem, лише читання тікетів
**Конфіг:** `npx -y @modelcontextprotocol/server-filesystem ./issues`: доступна лише тека `issues/`.

**Мінімальні права:** сервер бачить тільки `issues/`. У `deny` усі tools запису: `write_file`,
`edit_file`, `create_directory`, `move_file`. Перевірено: у списку tools моделі їх немає.

**Агенту можна:** читати й шукати файли тікетів. **Не можна:** змінювати їх, виходити за межі теки.

**Ризики:** текст тікета це дані, які пише людина, і в них може бути ін'єкція; еталонний сервер
не призначений для production.

## Чому не GitHub
Сценарій бере тікет з локального markdown-файлу, як дозволяє ТЗ. GitHub вимагає акаунта й токена,
а дані про токен не мають потрапляти в проєкт. Огляд GitHub та інших конекторів: `research/GUIDE.md`.
