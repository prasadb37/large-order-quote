import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, status

from .config import settings
from .estimator import UnknownSkuError, estimate
from .repository import ProductRepository, get_repository
from .schemas import EstimateRequest, EstimateResponse, Product

log = logging.getLogger("estimation")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load sample products on first start, so a fresh deployment works at once."""
    if settings.seed_sample_data:
        from .seed import SAMPLE
        try:
            repo = get_repository()
            if not repo.list_all():
                for product in SAMPLE:
                    repo.upsert(product)
                log.info("Seeded %d sample products", len(SAMPLE))
        except Exception as exc:  # don't crash the pod if Mongo is still starting
            log.warning("Seeding skipped: %s", exc)
    yield


app = FastAPI(title="Estimation Service",
              description="Estimates delivery dates for large order quotes from stock and plant capacity.",
              version="1.0.0", lifespan=lifespan)


@app.get("/health", tags=["ops"])
def health():
    """Liveness/readiness probe for Kubernetes and Azure Container Apps."""
    return {"status": "ok"}


@app.get("/products", response_model=list[Product], tags=["products"])
def list_products(repo: ProductRepository = Depends(get_repository)):
    return repo.list_all()


@app.put("/products/{sku}", response_model=Product, tags=["products"])
def upsert_product(sku: str, product: Product, repo: ProductRepository = Depends(get_repository)):
    if sku != product.sku:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "SKU in path and body must match")
    repo.upsert(product)
    return product


@app.post("/estimate", response_model=EstimateResponse, tags=["estimate"])
def create_estimate(req: EstimateRequest, repo: ProductRepository = Depends(get_repository)):
    products = repo.get_many([i.sku for i in req.items])
    try:
        return estimate(req, products, settings.processing_days, settings.shipping_days)
    except UnknownSkuError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Unknown SKU: {exc}") from exc
