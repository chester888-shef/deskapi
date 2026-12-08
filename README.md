# DeskAPI

Невеликий бекенд для support-команди: замовлення, платежі (мок), повернення, резерви, промокоди.
Навколо нього будується агентний тулінг (skills, MCP, hooks).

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
