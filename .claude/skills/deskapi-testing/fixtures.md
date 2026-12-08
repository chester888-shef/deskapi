# Фікстури (tests/conftest.py)

| Фікстура | Що дає |
|---|---|
| `client` | `TestClient` API поверх тестової бази, кожен запит має свою сесію БД |
| `auth` | заголовки: `auth["manager"]`, `auth["support"]`, `auth["analyst"]` |
| `make_order` | `make_order(15000, 5000)`: оплачене замовлення, по позиції на кожну ціну в центах; `charges=2` для подвійного списання |
| `session` | сесія SQLAlchemy для перевірки стану бази; очищає всі таблиці перед тестом |
| `engine` | engine тестової бази (один на прогін) |

```python
def test_support_cannot_refund_big_order(client, auth, make_order):
    order = make_order(250_00)
    response = client.post(
        f"/orders/{order.id}/refunds", json={"reason": "broken"}, headers=auth["support"]
    )
    assert response.status_code == 403
```

Для нового endpoint перевіряй усю матрицю прав: без токена (401) і кожну з трьох ролей.
