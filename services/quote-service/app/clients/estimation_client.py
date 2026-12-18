"""HTTP client for the estimation microservice (service-to-service call)."""
import logging
from dataclasses import dataclass
from datetime import date

import httpx

from ..config import settings

log = logging.getLogger(__name__)


class EstimationUnavailable(Exception):
    """The other service is down or slow. The caller decides how to degrade."""


class UnknownSku(Exception):
    pass


@dataclass
class EstimateResult:
    estimated_delivery_date: date
    status: str


class EstimationClient:
    def __init__(self, base_url: str, timeout: float):
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout

    def estimate(self, order_date: date, requested_date: date | None,
                 items: list[dict]) -> EstimateResult:
        payload = {"order_date": order_date.isoformat(),
                   "requested_date": requested_date.isoformat() if requested_date else None,
                   "items": items}
        try:
            resp = httpx.post(f"{self._base_url}/estimate", json=payload, timeout=self._timeout)
        except httpx.HTTPError as exc:
            log.warning("Estimation service unreachable: %s", exc)
            raise EstimationUnavailable() from exc

        if resp.status_code == 404:
            raise UnknownSku(resp.json().get("detail", "Unknown SKU"))
        if resp.status_code >= 500:
            raise EstimationUnavailable()
        resp.raise_for_status()
        body = resp.json()
        return EstimateResult(date.fromisoformat(body["estimated_delivery_date"]), body["status"])


def get_estimation_client() -> EstimationClient:
    return EstimationClient(settings.estimation_service_url, settings.estimation_timeout_seconds)
