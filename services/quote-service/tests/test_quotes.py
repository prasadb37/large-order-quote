QUOTE = {
    "customer_name": "ACME Refineries",
    "salesperson": "prasad",
    "order_date": "2026-12-14",
    "requested_date": "2027-01-31",
    "items": [{"sku": "PUMP-100", "quantity": 40}, {"sku": "VALVE-12", "quantity": 100}],
}


def test_create_quote_gets_estimate(client):
    resp = client.post("/quotes", json=QUOTE)
    assert resp.status_code == 201
    body = resp.json()
    assert body["estimated_delivery_date"] == "2027-01-20"
    assert body["delivery_status"] == "ON_TRACK"
    assert len(body["items"]) == 2


def test_quote_saved_as_pending_when_estimator_down(client, fake_estimator):
    fake_estimator.mode = "down"
    body = client.post("/quotes", json=QUOTE).json()
    assert body["delivery_status"] == "PENDING"
    assert body["estimated_delivery_date"] is None


def test_re_estimate_after_recovery(client, fake_estimator):
    fake_estimator.mode = "down"
    quote_id = client.post("/quotes", json=QUOTE).json()["id"]
    fake_estimator.mode = "ok"
    body = client.post(f"/quotes/{quote_id}/re-estimate").json()
    assert body["delivery_status"] == "ON_TRACK"


def test_unknown_sku_returns_422(client):
    bad = {**QUOTE, "items": [{"sku": "BAD", "quantity": 1}]}
    assert client.post("/quotes", json=bad).status_code == 422


def test_get_and_filter(client):
    quote_id = client.post("/quotes", json=QUOTE).json()["id"]
    assert client.get(f"/quotes/{quote_id}").status_code == 200
    assert client.get("/quotes/9999").status_code == 404
    assert len(client.get("/quotes", params={"delivery_status": "ON_TRACK"}).json()) == 1
    assert client.get("/quotes", params={"delivery_status": "AT_RISK"}).json() == []
