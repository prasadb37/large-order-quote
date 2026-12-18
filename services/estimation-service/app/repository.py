"""Repository pattern: the API talks to this interface, not to Mongo directly.
Tests swap in InMemoryProductRepository, like mocking a repo in .NET."""
from typing import Protocol

from pymongo import MongoClient

from .config import settings
from .schemas import Product


class ProductRepository(Protocol):
    def get_many(self, skus: list[str]) -> dict[str, Product]: ...
    def list_all(self) -> list[Product]: ...
    def upsert(self, product: Product) -> None: ...


class MongoProductRepository:
    def __init__(self, url: str, db_name: str):
        self._client = MongoClient(url, serverSelectionTimeoutMS=5000)
        self._col = self._client[db_name]["products"]
        self._col.create_index("sku", unique=True)

    def get_many(self, skus):
        docs = self._col.find({"sku": {"$in": skus}}, {"_id": 0})
        return {d["sku"]: Product(**d) for d in docs}

    def list_all(self):
        return [Product(**d) for d in self._col.find({}, {"_id": 0})]

    def upsert(self, product):
        self._col.update_one({"sku": product.sku}, {"$set": product.model_dump()}, upsert=True)

    def ping(self) -> bool:
        self._client.admin.command("ping")
        return True


class InMemoryProductRepository:
    def __init__(self, products: list[Product] | None = None):
        self._data = {p.sku: p for p in (products or [])}

    def get_many(self, skus):
        return {s: self._data[s] for s in skus if s in self._data}

    def list_all(self):
        return list(self._data.values())

    def upsert(self, product):
        self._data[product.sku] = product


_repo: MongoProductRepository | None = None


def get_repository() -> ProductRepository:
    """FastAPI dependency. Created lazily so the app starts even if Mongo is slow."""
    global _repo
    if _repo is None:
        _repo = MongoProductRepository(settings.mongo_url, settings.mongo_db)
    return _repo
