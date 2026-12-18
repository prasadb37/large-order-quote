import os

# Use in-memory SQLite for tests, so no Postgres is needed in CI.
os.environ["DATABASE_URL"] = "sqlite://"

from datetime import date  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.clients.estimation_client import (EstimateResult,  # noqa: E402
                                           EstimationUnavailable, UnknownSku,
                                           get_estimation_client)
from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402


class FakeEstimationClient:
    """Stands in for the real HTTP client, so tests don't need the other service."""
    def __init__(self):
        self.mode = "ok"

    def estimate(self, order_date, requested_date, items):
        if self.mode == "down":
            raise EstimationUnavailable()
        if any(i["sku"] == "BAD" for i in items):
            raise UnknownSku("Unknown SKU: BAD")
        return EstimateResult(date(2027, 1, 20), "ON_TRACK")


@pytest.fixture
def fake_estimator():
    return FakeEstimationClient()


@pytest.fixture
def client(fake_estimator):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False},
                           poolclass=StaticPool)
    Base.metadata.create_all(engine)
    TestSession = sessionmaker(bind=engine, expire_on_commit=False)

    def override_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_estimation_client] = lambda: fake_estimator
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
