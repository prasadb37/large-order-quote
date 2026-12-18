from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..clients.estimation_client import (EstimationClient, EstimationUnavailable,
                                         UnknownSku, get_estimation_client)
from ..database import get_db
from ..models import Quote, QuoteItem
from ..schemas import QuoteCreate, QuoteOut

router = APIRouter(prefix="/quotes", tags=["quotes"])


def _apply_estimate(quote: Quote, client: EstimationClient) -> None:
    """Call the estimation service. If it's down, save the quote as PENDING
    instead of failing the whole request (graceful degradation)."""
    try:
        result = client.estimate(quote.order_date, quote.requested_date,
                                 [{"sku": i.sku, "quantity": i.quantity} for i in quote.items])
    except EstimationUnavailable:
        quote.delivery_status = "PENDING"
        return
    quote.estimated_delivery_date = result.estimated_delivery_date
    quote.delivery_status = result.status


@router.post("", response_model=QuoteOut, status_code=status.HTTP_201_CREATED)
def create_quote(body: QuoteCreate, db: Session = Depends(get_db),
                 client: EstimationClient = Depends(get_estimation_client)):
    quote = Quote(**body.model_dump(exclude={"items"}),
                  items=[QuoteItem(**i.model_dump()) for i in body.items])
    try:
        _apply_estimate(quote, client)
    except UnknownSku as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    db.add(quote)
    db.commit()
    db.refresh(quote)
    return quote


@router.get("", response_model=list[QuoteOut])
def list_quotes(db: Session = Depends(get_db),
                delivery_status: str | None = Query(None, description="e.g. AT_RISK"),
                skip: int = Query(0, ge=0), limit: int = Query(50, le=200)):
    stmt = select(Quote).order_by(Quote.id.desc()).offset(skip).limit(limit)
    if delivery_status:
        stmt = stmt.where(Quote.delivery_status == delivery_status)
    return db.scalars(stmt).all()


@router.get("/{quote_id}", response_model=QuoteOut)
def get_quote(quote_id: int, db: Session = Depends(get_db)):
    quote = db.get(Quote, quote_id)
    if quote is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Quote not found")
    return quote


@router.post("/{quote_id}/re-estimate", response_model=QuoteOut)
def re_estimate(quote_id: int, db: Session = Depends(get_db),
                client: EstimationClient = Depends(get_estimation_client)):
    """Re-run the estimate, e.g. after stock or capacity changed."""
    quote = db.get(Quote, quote_id)
    if quote is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Quote not found")
    try:
        _apply_estimate(quote, client)
    except UnknownSku as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    db.commit()
    db.refresh(quote)
    return quote
