"""Tests run against a real PostgreSQL database named <name>_test."""

from collections.abc import Callable

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.orm import Session

from app.auth import hash_token
from app.config import database_url
from app.db import get_session
from app.main import app
from app.models import Base, Order, OrderItem, Payment, User


@pytest.fixture(scope="session")
def engine():
    main_url = make_url(database_url())
    test_url = main_url.set(database=f"{main_url.database}_test")
    admin = create_engine(main_url, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f'DROP DATABASE IF EXISTS "{test_url.database}" WITH (FORCE)'))
        connection.execute(text(f'CREATE DATABASE "{test_url.database}"'))
    admin.dispose()

    config = Config("alembic.ini")
    config.set_main_option(
        "sqlalchemy.url", test_url.render_as_string(hide_password=False).replace("%", "%%")
    )
    command.upgrade(config, "head")

    test_engine = create_engine(test_url)
    yield test_engine
    test_engine.dispose()


@pytest.fixture
def session(engine):
    tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    with Session(engine, expire_on_commit=False) as db_session:
        yield db_session


@pytest.fixture
def client(engine, session):
    def override():
        with Session(engine, expire_on_commit=False) as request_session:
            yield request_session

    app.dependency_overrides[get_session] = override
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def auth(session) -> dict[str, dict[str, str]]:
    """auth["support"] -> headers of a support user."""
    headers = {}
    for role in ("manager", "support", "analyst"):
        token = f"test-token-{role}"
        session.add(User(email=f"{role}@example.com", role=role, token_hash=hash_token(token)))
        headers[role] = {"Authorization": f"Bearer {token}"}
    session.commit()
    return headers


@pytest.fixture
def make_order(session) -> Callable[..., Order]:
    """make_order(10000, 5000) -> paid order with one line per price (cents)."""
    counter = iter(range(1, 10_000))

    def make(*prices: int, charges: int = 1) -> Order:
        n = next(counter)
        total = sum(prices)
        order = Order(
            number=f"T-{n}",
            customer_email="buyer@example.com",
            customer_name="Buyer",
            status="paid",
            subtotal_cents=total,
            discount_cents=0,
            total_cents=total,
        )
        order.items = [
            OrderItem(sku="S", name="Thing", quantity=1, unit_price_cents=p, discount_cents=0)
            for p in prices
        ]
        order.payments = [
            Payment(amount_cents=total, status="captured", provider_ref=f"t-{n}-{i}")
            for i in range(charges)
        ]
        session.add(order)
        session.commit()
        return order

    return make
