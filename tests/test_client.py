from datetime import date
from decimal import Decimal

import httpx
import pytest

from fx_rates_pipeline.ingest import client as client_mod
from fx_rates_pipeline.ingest.client import RatesResponse, fetch_rates, to_rows

SAMPLE = {
    "amount": 1.0,
    "base": "EUR",
    "start_date": "2024-01-02",
    "end_date": "2024-01-03",
    "rates": {
        "2024-01-02": {"USD": 1.0956, "GBP": 0.86518},
        "2024-01-03": {"USD": 1.0919, "GBP": 0.86278},
    },
}


@pytest.fixture
def fake_api(monkeypatch):
    """Route httpx.Client through a MockTransport and skip the retry pauses."""
    real_client = httpx.Client
    calls = {"n": 0}

    def install(handler):
        def counting_handler(request: httpx.Request) -> httpx.Response:
            calls["n"] += 1
            return handler(request)

        transport = httpx.MockTransport(counting_handler)
        monkeypatch.setattr(
            client_mod.httpx,
            "Client",
            lambda **kwargs: real_client(transport=transport, **kwargs),
        )
        return calls

    monkeypatch.setattr(client_mod.time, "sleep", lambda _seconds: None)
    return install


def test_to_rows_flattens_response():
    rows = to_rows(RatesResponse.model_validate(SAMPLE))

    assert len(rows) == 4
    assert (date(2024, 1, 2), "EUR", "USD", Decimal("1.0956")) in rows
    assert all(isinstance(rate, Decimal) for *_, rate in rows)


def test_to_rows_empty_response():
    assert to_rows(RatesResponse(base="EUR", rates={})) == []


def test_fetch_rates_requests_range_from_eur(fake_api):
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["path"] = request.url.path
        seen["from"] = request.url.params["from"]
        return httpx.Response(200, json=SAMPLE)

    fake_api(handler)
    resp = fetch_rates(date(2024, 1, 2), date(2024, 1, 3))

    assert seen == {"path": "/v1/2024-01-02..2024-01-03", "from": "EUR"}
    assert resp.base == "EUR"


def test_fetch_rates_retries_on_server_error(fake_api):
    responses = iter([httpx.Response(503), httpx.Response(200, json=SAMPLE)])
    calls = fake_api(lambda _request: next(responses))

    resp = fetch_rates(date(2024, 1, 2), date(2024, 1, 3))

    assert calls["n"] == 2
    assert len(resp.rates) == 2


def test_fetch_rates_does_not_retry_client_error(fake_api):
    calls = fake_api(lambda _request: httpx.Response(404))

    with pytest.raises(httpx.HTTPStatusError):
        fetch_rates(date(2024, 1, 2), date(2024, 1, 3))
    assert calls["n"] == 1


def test_fetch_rates_gives_up_after_retries(fake_api):
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("network down", request=request)

    calls = fake_api(handler)

    with pytest.raises(RuntimeError, match="after 3 attempts"):
        fetch_rates(date(2024, 1, 2), date(2024, 1, 3))
    assert calls["n"] == 3
