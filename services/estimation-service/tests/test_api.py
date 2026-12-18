import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.repository import InMemoryProductRepository, get_repository
from app.schemas import Product


@pytest.fixture
def client():
    repo = InMemoryProductRepository([
        Product(sku="A", name="A", stock_on_hand=10, daily_capacity=5, lead_time_days=3)])
    app.dependency_overrides[get_repository] = lambda: repo
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_estimate_endpoint(client):
    body = {"order_date": "2026-12-14", "requested_date": "2027-01-15",
            "items": [{"sku": "A", "quantity": 20}]}
    resp = client.post("/estimate", json=body)
    assert resp.status_code == 200
    assert resp.json()["status"] == "ON_TRACK"


def test_estimate_unknown_sku_is_404(client):
    body = {"order_date": "2026-12-14", "items": [{"sku": "NOPE", "quantity": 1}]}
    assert client.post("/estimate", json=body).status_code == 404


def test_validation_rejects_zero_quantity(client):
    body = {"order_date": "2026-12-14", "items": [{"sku": "A", "quantity": 0}]}
    assert client.post("/estimate", json=body).status_code == 422
