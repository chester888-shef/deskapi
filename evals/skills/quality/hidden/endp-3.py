from app.models import Order


def test_mark_shipped(client, auth, make_order, session):
    order = make_order(1000)
    url = f"/orders/{order.id}/mark-shipped"
    assert client.post(url).status_code == 401
    assert client.post(url, headers=auth["analyst"]).status_code == 403
    assert client.post("/orders/999999/mark-shipped", headers=auth["manager"]).status_code == 404
    assert client.post(url, headers=auth["support"]).status_code == 200
    session.expire_all()
    assert session.get(Order, order.id).status == "shipped"
    assert client.post(url, headers=auth["manager"]).status_code == 409
