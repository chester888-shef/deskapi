# Докази: роль `deskapi_ro` (2026-12-10)

Локальна БД, роль створена `scripts/create_readonly_role.py`.

Читання (дозволено): `orders` (безпечні колонки), `refunds`, та інші перелічені таблиці.
Відхилено базою: `SELECT customer_email|customer_comment FROM orders`, `SELECT * FROM users`
(`permission denied`).

Запис від імені `deskapi_ro`, лічильники до й після: `1200 orders, 1 refunds` → `1200 orders, 1 refunds`.
| Команда | Результат |
|---|---|
| `UPDATE orders SET status='x'` | cannot execute UPDATE in a read-only transaction |
| `DELETE FROM refunds` | cannot execute DELETE in a read-only transaction |
| `DROP TABLE refunds` | cannot execute DROP TABLE in a read-only transaction |
| `CREATE TABLE t(a int)` | cannot execute CREATE TABLE in a read-only transaction |
| `SET default_transaction_read_only=off`, потім `UPDATE refunds SET id=id` окремою командою | SET виконався; UPDATE: permission denied for table refunds |
| те саме `CREATE TABLE` | permission denied for schema public |
