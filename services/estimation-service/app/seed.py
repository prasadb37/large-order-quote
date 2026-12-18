"""Load sample products: python -m app.seed"""
from .repository import get_repository
from .schemas import Product

SAMPLE = [
    Product(sku="PUMP-100", name="Centrifugal Pump 100HP", stock_on_hand=20, daily_capacity=5, lead_time_days=4),
    Product(sku="VALVE-12", name="12in Gate Valve", stock_on_hand=200, daily_capacity=50, lead_time_days=2),
    Product(sku="MOTOR-75", name="75kW Induction Motor", stock_on_hand=0, daily_capacity=3, lead_time_days=7),
]

if __name__ == "__main__":
    repo = get_repository()
    for p in SAMPLE:
        repo.upsert(p)
    print(f"Seeded {len(SAMPLE)} products")
