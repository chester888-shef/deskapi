from sqlalchemy import select

from app.models import AuditLog, PromoCode


def test_deactivate(client, auth, session):
    promo = PromoCode(code="HID1", kind="percent", value=10)
    session.add(promo)
    session.commit()
    url = f"/promo-codes/{promo.id}/deactivate"
    assert client.post(url).status_code == 401
    assert client.post(url, headers=auth["support"]).status_code == 403
    assert client.post(url, headers=auth["analyst"]).status_code == 403
    assert client.post("/promo-codes/999999/deactivate", headers=auth["manager"]).status_code == 404
    assert client.post(url, headers=auth["manager"]).status_code == 200
    session.expire_all()
    assert session.get(PromoCode, promo.id).active is False
    rows = session.scalars(select(AuditLog).where(AuditLog.entity_id == promo.id)).all()
    assert len(rows) >= 1
