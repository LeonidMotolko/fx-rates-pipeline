import time
from datetime import date
from decimal import Decimal

import httpx
from pydantic import BaseModel

BASE_URL = "https://api.frankfurter.dev/v1"


class RatesResponse(BaseModel):
    """API response: {"base": "EUR", "rates": {"2024-01-02": {"USD": 1.0956, ...}, ...}}"""

    base: str
    rates: dict[date, dict[str, Decimal]]


def fetch_rates(start: date, end: date, retries: int = 3) -> RatesResponse:
    url = f"{BASE_URL}/{start.isoformat()}..{end.isoformat()}"
    last_error: Exception | None = None

    for attempt in range(1, retries + 1):
        try:
            with httpx.Client(timeout=10) as client:
                response = client.get(url, params={"from": "EUR"})
                response.raise_for_status()
                return RatesResponse.model_validate(response.json())
        except httpx.HTTPStatusError as e:
            if e.response.status_code < 500:
                raise
            last_error = e
        except httpx.TransportError as e:
            last_error = e

        if attempt < retries:
            time.sleep(2 * attempt)

    raise RuntimeError(
        f"Frankfurter API failed after {retries} attempts"
    ) from last_error


def to_rows(resp: RatesResponse) -> list[tuple[date, str, str, Decimal]]:
    """Flatten the API response into (rate_date, base, currency, rate) rows for INSERT."""
    rows = []
    for rate_date, by_currency in resp.rates.items():
        for currency, rate in by_currency.items():
            rows.append((rate_date, resp.base, currency, rate))
    return rows
