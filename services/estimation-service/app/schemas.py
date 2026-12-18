from datetime import date
from enum import Enum

from pydantic import BaseModel, Field


class Product(BaseModel):
    sku: str
    name: str
    stock_on_hand: int = Field(ge=0)
    daily_capacity: int = Field(gt=0, description="Units the plant can make per working day")
    lead_time_days: int = Field(ge=0, description="Raw-material lead time before production starts")


class LineItem(BaseModel):
    sku: str
    quantity: int = Field(gt=0)


class EstimateRequest(BaseModel):
    order_date: date
    requested_date: date | None = None
    items: list[LineItem] = Field(min_length=1)


class DeliveryStatus(str, Enum):
    ON_TRACK = "ON_TRACK"
    AT_RISK = "AT_RISK"
    NO_TARGET = "NO_TARGET"


class LineEstimate(BaseModel):
    sku: str
    quantity: int
    from_stock: int
    to_produce: int
    ready_date: date


class EstimateResponse(BaseModel):
    estimated_delivery_date: date
    status: DeliveryStatus
    lines: list[LineEstimate]
