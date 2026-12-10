from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import func, select

from app.models import AuditLog, Refund


def refund(client, headers, order, **body):
    body.setdefault("reason", "damaged parcel")
    return client.post(f"/orders/{order.id}/refunds", json=body, headers=headers)


def test_analyst_cannot_refund(client, auth, make_order):
    assert refund(client, auth["analyst"], make_order(1000)).status_code == 403


def test_support_limit_is_200_eur(client, auth, make_order):
    assert refund(client, auth["support"], make_order(200_00)).status_code == 200
    assert refund(client, auth["support"], make_order(200_01)).status_code == 403


def test_support_cannot_split_a_refund_to_pass_the_limit(client, auth, make_order):
    order = make_order(150_00, 150_00)
    first, second = (item.id for item in order.items)
    assert refund(client, auth["support"], order, item_ids=[first]).status_code == 200
    assert refund(client, auth["support"], order, item_ids=[second]).status_code == 403
    assert refund(client, auth["manager"], order, item_ids=[second]).status_code == 200


def test_cannot_refund_more_than_paid(client, auth, make_order):
    order = make_order(1000)
    assert refund(client, auth["manager"], order).json()["order_status"] == "refunded"
    assert refund(client, auth["manager"], order).status_code == 409


def test_duplicate_charge_can_be_returned_once(client, auth, make_order):
    order = make_order(1000, charges=2)
    payment_id = order.payments[1].id
    response = refund(client, auth["support"], order, payment_id=payment_id)
    assert response.json()["order_status"] == "paid"
    assert refund(client, auth["support"], order, payment_id=payment_id).status_code == 409


def test_dry_run_changes_nothing(client, auth, make_order, session):
    response = refund(client, auth["manager"], make_order(1000), dry_run=True)
    assert response.json()["amount_cents"] == 1000
    assert session.scalar(select(func.count()).select_from(Refund)) == 0
    assert session.scalar(select(func.count()).select_from(AuditLog)) == 0


def test_audit_log_marks_mcp_channel(client, auth, make_order):
    order = make_order(1000)
    refund(client, {**auth["manager"], "X-Client-Channel": "mcp"}, order)
    history = client.get(f"/orders/{order.id}", headers=auth["analyst"]).json()["history"]
    assert [(e["action"], e["channel"]) for e in history] == [("refund", "mcp")]


def test_parallel_refunds_never_exceed_payment(client, auth, make_order, session):
    order = make_order(1000)
    with ThreadPoolExecutor(max_workers=8) as pool:
        codes = list(
            pool.map(lambda _: refund(client, auth["manager"], order).status_code, range(8))
        )
    assert sorted(codes) == [200] + [409] * 7
    assert session.scalar(select(func.sum(Refund.amount_cents))) == 1000


def audit_rows(session, action):
    session.expire_all()
    return list(session.scalars(select(AuditLog).where(AuditLog.action == action)))


def test_refused_refund_over_limit_is_audited_once(client, auth, make_order, session):
    order = make_order(250_00)
    headers = dict(auth["support"], **{"X-Client-Channel": "mcp"})
    assert refund(client, headers, order).status_code == 403
    rows = audit_rows(session, "refund_denied")
    assert len(rows) == 1
    assert (rows[0].entity_type, rows[0].entity_id, rows[0].channel) == ("order", order.id, "mcp")
    assert rows[0].details["amount_cents"] == 250_00
    assert isinstance(rows[0].details["amount_cents"], int)
    assert audit_rows(session, "refund") == []


def test_refused_refund_already_refunded_is_audited(client, auth, make_order, session):
    order = make_order(1000)
    assert refund(client, auth["manager"], order).status_code == 200
    assert refund(client, auth["manager"], order).status_code == 409
    assert len(audit_rows(session, "refund")) == 1
    assert len(audit_rows(session, "refund_denied")) == 1


def test_refused_refund_wrong_items_is_audited_and_response_unchanged(
    client, auth, make_order, session
):
    order = make_order(1000)
    response = refund(client, auth["manager"], order, item_ids=[999_999])
    assert response.status_code == 409
    assert "999999" in response.json()["detail"]
    assert len(audit_rows(session, "refund_denied")) == 1


def test_successful_refund_has_no_denied_row(client, auth, make_order, session):
    assert refund(client, auth["support"], make_order(100_00)).status_code == 200
    assert len(audit_rows(session, "refund")) == 1
    assert audit_rows(session, "refund_denied") == []
