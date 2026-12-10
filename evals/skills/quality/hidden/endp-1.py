URL = "/reports/refunds?date_from=2000-01-01&date_to=2100-01-01"


def test_refund_report(client, auth, make_order):
    assert client.get(URL, headers=auth["analyst"]).json() == {"count": 0, "total_cents": 0}
    order = make_order(5000)
    r = client.post(
        f"/orders/{order.id}/refunds", json={"reason": "damaged parcel"}, headers=auth["manager"]
    )
    assert r.status_code == 200
    for role in ("manager", "support", "analyst"):
        response = client.get(URL, headers=auth[role])
        assert response.status_code == 200
        assert response.json() == {"count": 1, "total_cents": 5000}
    assert client.get(URL).status_code == 401
