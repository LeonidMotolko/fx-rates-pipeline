"""Integration test against a real PostgreSQL. Skipped unless POSTGRES_DB is set."""

import os
from datetime import date
from decimal import Decimal

import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("POSTGRES_DB"), reason="needs PostgreSQL (set POSTGRES_* env vars)"
)

ROWS = [
    (date(2020, 1, 2), "EUR", "USD", Decimal("1.1193")),
    (date(2020, 1, 2), "EUR", "GBP", Decimal("0.84828")),
]


@pytest.fixture
def conn():
    from fx_rates_pipeline.ingest.db import ensure_schema, get_connection

    with get_connection() as connection:
        ensure_schema(connection)
        yield connection
        with connection.transaction():
            connection.execute(
                "DELETE FROM raw.fx_rates WHERE rate_date = '2020-01-02'"
            )


def count_test_rows(conn) -> int:
    return conn.execute(
        "SELECT count(*) FROM raw.fx_rates WHERE rate_date = '2020-01-02'"
    ).fetchone()[0]


def test_upsert_is_idempotent(conn):
    from fx_rates_pipeline.ingest.load import upsert_rows

    upsert_rows(conn, ROWS)
    upsert_rows(conn, ROWS)

    assert count_test_rows(conn) == 2


def test_upsert_updates_corrected_rate(conn):
    from fx_rates_pipeline.ingest.load import upsert_rows

    upsert_rows(conn, ROWS)
    upsert_rows(conn, [(date(2020, 1, 2), "EUR", "USD", Decimal("1.2000"))])

    rate = conn.execute(
        "SELECT rate FROM raw.fx_rates WHERE rate_date = '2020-01-02' AND currency = 'USD'"
    ).fetchone()[0]
    assert rate == Decimal("1.200000")
    assert count_test_rows(conn) == 2
