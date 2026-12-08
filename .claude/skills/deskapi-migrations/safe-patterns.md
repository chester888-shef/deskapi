# Безпечні шаблони

## Індекс на наявній таблиці
`CONCURRENTLY` не блокує запис, але не працює всередині транзакції:

```python
def upgrade() -> None:
    with op.get_context().autocommit_block():
        op.create_index(
            "ix_orders_total_cents", "orders", ["total_cents"], postgresql_concurrently=True
        )


def downgrade() -> None:
    with op.get_context().autocommit_block():
        op.drop_index("ix_orders_total_cents", "orders", postgresql_concurrently=True)
```

Якщо побудова впала, лишається недійсний індекс: видали його й запусти знову.

## Нова обов'язкова колонка
- Є сталий default: `sa.Column("source", sa.String(16), nullable=False, server_default="web")`.
  PostgreSQL 11+ не переписує таблицю.
- Значення треба обчислити: (1) колонка nullable, (2) код почав її заповнювати, (3) заповнення
  старих рядків порціями, (4) `NOT NULL` окремою міграцією.

## NOT NULL, CHECK, FOREIGN KEY на великій таблиці
Спершу `NOT VALID` (`postgresql_not_valid=True`), потім окремо
`op.execute("ALTER TABLE orders VALIDATE CONSTRAINT <назва>")`: перевірка не блокує запис.

## Перейменування чи видалення колонки
Старий код ще працює під час викладки. Спершу додай нову, перенеси код і дані, видали стару в
наступному релізі.

## Data migration
Порціями по кілька тисяч рядків, повторний запуск не псує дані.

## Не чекати на блокування вічно
`op.execute("SET lock_timeout = '3s'")` перед `ALTER TABLE`.
