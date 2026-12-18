from datetime import date

from pydantic import BaseModel, ConfigDict, Field


class QuoteItemIn(BaseModel):
    sku: str = Field(min_length=1, max_length=50)
    quantity: int = Field(gt=0)


class QuoteCreate(BaseModel):
    customer_name: str = Field(min_length=1, max_length=200)
    salesperson: str = Field(min_length=1, max_length=100)
    order_date: date
    requested_date: date | None = None
    items: list[QuoteItemIn] = Field(min_length=1)


class QuoteItemOut(QuoteItemIn):
    model_config = ConfigDict(from_attributes=True)
    id: int


class QuoteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_name: str
    salesperson: str
    order_date: date
    requested_date: date | None
    estimated_delivery_date: date | None
    delivery_status: str
    items: list[QuoteItemOut]
