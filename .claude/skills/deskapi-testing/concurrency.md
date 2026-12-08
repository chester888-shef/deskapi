# Тест паралельних запитів

Зразок: `test_parallel_refunds_never_exceed_payment` у `tests/test_refunds.py`.

```python
with ThreadPoolExecutor(max_workers=8) as pool:
    codes = list(pool.map(lambda _: send_request().status_code, range(8)))
assert sorted(codes) == [200] + [409] * 7
assert session.scalar(select(func.sum(Refund.amount_cents))) == 1000
```

Правила:
- У потоках викликай лише `client`. `session` між потоками не передавай.
- Перевіряй і коди відповідей, і стан бази.
- Захист від гонки: `SELECT ... FOR UPDATE` (`with_for_update()`) на рядку замовлення.
- Переконайся, що тест здатен впасти: тимчасово прибери блокування, запусти кілька разів, поверни.
