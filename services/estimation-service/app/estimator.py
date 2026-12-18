"""Pure business logic: no FastAPI, no database. Easy to unit test."""
import math
from datetime import date, timedelta

from .schemas import (DeliveryStatus, EstimateRequest, EstimateResponse,
                      LineEstimate, Product)


class UnknownSkuError(Exception):
    pass


def add_business_days(start: date, days: int) -> date:
    """Move forward `days` working days, skipping Saturday and Sunday."""
    current = start
    while days > 0:
        current += timedelta(days=1)
        if current.weekday() < 5:
            days -= 1
    return current


def estimate(req: EstimateRequest, products: dict[str, Product],
             processing_days: int, shipping_days: int) -> EstimateResponse:
    lines: list[LineEstimate] = []
    for item in req.items:
        product = products.get(item.sku)
        if product is None:
            raise UnknownSkuError(item.sku)

        from_stock = min(item.quantity, product.stock_on_hand)
        to_produce = item.quantity - from_stock
        if to_produce == 0:
            work_days = processing_days
        else:
            production_days = math.ceil(to_produce / product.daily_capacity)
            work_days = product.lead_time_days + production_days + processing_days

        lines.append(LineEstimate(
            sku=item.sku, quantity=item.quantity, from_stock=from_stock,
            to_produce=to_produce,
            ready_date=add_business_days(req.order_date, work_days)))

    # The order ships complete, so the slowest line decides the date.
    slowest = max(line.ready_date for line in lines)
    delivery = add_business_days(slowest, shipping_days)

    if req.requested_date is None:
        status = DeliveryStatus.NO_TARGET
    elif delivery <= req.requested_date:
        status = DeliveryStatus.ON_TRACK
    else:
        status = DeliveryStatus.AT_RISK

    return EstimateResponse(estimated_delivery_date=delivery, status=status, lines=lines)
