from datetime import date

import pytest

from app.estimator import UnknownSkuError, add_business_days, estimate
from app.schemas import DeliveryStatus, EstimateRequest, LineItem, Product

PRODUCTS = {
    "A": Product(sku="A", name="A", stock_on_hand=10, daily_capacity=5, lead_time_days=3),
}
MONDAY = date(2026, 12, 14)


def test_add_business_days_skips_weekend():
    friday = date(2026, 12, 18)
    assert add_business_days(friday, 1) == date(2026, 12, 21)  # next Monday


@pytest.mark.parametrize("qty,expected_ready", [
    (10, date(2026, 12, 16)),   # all from stock: 2 processing days
    (20, date(2026, 12, 23)),   # 10 to make: 3 lead + 2 production + 2 processing = 7
])
def test_line_ready_date(qty, expected_ready):
    req = EstimateRequest(order_date=MONDAY, items=[LineItem(sku="A", quantity=qty)])
    result = estimate(req, PRODUCTS, processing_days=2, shipping_days=3)
    assert result.lines[0].ready_date == expected_ready
    assert result.status == DeliveryStatus.NO_TARGET


def test_status_at_risk_when_requested_date_too_early():
    req = EstimateRequest(order_date=MONDAY, requested_date=MONDAY,
                          items=[LineItem(sku="A", quantity=5)])
    assert estimate(req, PRODUCTS, 2, 3).status == DeliveryStatus.AT_RISK


def test_unknown_sku_raises():
    req = EstimateRequest(order_date=MONDAY, items=[LineItem(sku="ZZZ", quantity=1)])
    with pytest.raises(UnknownSkuError):
        estimate(req, PRODUCTS, 2, 3)
