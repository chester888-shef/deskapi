from datetime import UTC, datetime

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext

from app.models import Base
from app.seed import seed

WRITES = [
    ("/orders/1/refunds", {"reason": "test"}),
    ("/orders/1/resend-receipt", None),
    ("/promo-codes", {"code": "ABC", "kind": "percent", "value": 5}),
]


@pytest.mark.parametrize("path,body", WRITES)
def test_writes_need_a_token_and_analyst_is_read_only(client, auth, path, body):
    assert client.post(path, json=body).status_code == 401
    assert client.post(path, json=body, headers=auth["analyst"]).status_code == 403


def test_only_manager_creates_promo_codes(client, auth):
    body = {"code": "SUMMER", "kind": "percent", "value": 15}
    assert client.post("/promo-codes", json=body, headers=auth["support"]).status_code == 403
    assert client.post("/promo-codes", json=body, headers=auth["manager"]).status_code == 201
    assert client.post("/promo-codes", json=body, headers=auth["manager"]).status_code == 409


def test_search_filters_and_paginates(client, auth, make_order):
    for _ in range(3):
        make_order(500)
    page = client.get("/orders?email=BUYER@example.com&page_size=2", headers=auth["analyst"]).json()
    assert (page["total"], len(page["items"])) == (3, 2)


def test_report_and_price_breakdown(client, auth, make_order):
    order = make_order(1000, 200)
    today = datetime.now(UTC).date()
    report = client.get(
        f"/reports/sales?date_from={today}&date_to={today}", headers=auth["analyst"]
    ).json()
    assert (report["orders_count"], report["net_cents"]) == (1, 1200)
    price = client.get(f"/orders/{order.id}/price", headers=auth["analyst"]).json()
    assert price["total_cents"] == sum(line["net_cents"] for line in price["lines"])


def test_seed_runs(client, session):
    seed(session, count=100)
    assert client.get("/health").status_code == 200


def test_migrations_match_models(engine):
    with engine.connect() as connection:
        assert compare_metadata(MigrationContext.configure(connection), Base.metadata) == []
