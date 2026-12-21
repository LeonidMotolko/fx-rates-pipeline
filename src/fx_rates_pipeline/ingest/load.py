import argparse
from datetime import date

import psycopg

from fx_rates_pipeline.ingest.client import fetch_rates, to_rows
from fx_rates_pipeline.ingest.db import ensure_schema, get_connection

DEFAULT_START = date(2026, 6, 1)

UPSERT_SQL = """
    INSERT INTO raw.fx_rates (rate_date, base, currency, rate)
    VALUES (%s, %s, %s, %s)
    ON CONFLICT (rate_date, base, currency)
    DO UPDATE SET rate = EXCLUDED.rate, loaded_at = now()
"""


def get_start_date(conn: psycopg.Connection) -> date:
    """Last loaded date (reloaded on purpose), or DEFAULT_START if the table is empty."""
    with conn.cursor() as cur:
        cur.execute("SELECT max(rate_date) FROM raw.fx_rates")
        last = cur.fetchone()[0]
    return last or DEFAULT_START


def upsert_rows(conn: psycopg.Connection, rows: list[tuple]) -> int:
    """Insert or update rows in one transaction; returns how many rows were sent."""
    if not rows:
        return 0
    with conn.transaction(), conn.cursor() as cur:
        cur.executemany(UPSERT_SQL, rows)
    return len(rows)


def run(start: date | None = None, end: date | None = None) -> int:
    """Load rates for [start, end]; with no start, continue from the last loaded date."""
    end = end or date.today()
    with get_connection() as conn:
        ensure_schema(conn)
        start = start or get_start_date(conn)
        if start > end:
            print(f"Nothing to load: start {start} is after end {end}")
            return 0
        rows = to_rows(fetch_rates(start, end))
        loaded = upsert_rows(conn, rows)
    print(f"Loaded {loaded} rows for {start}..{end}")
    return loaded


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Load ECB exchange rates into raw.fx_rates"
    )
    parser.add_argument(
        "--start", type=date.fromisoformat, help="YYYY-MM-DD; default: last loaded date"
    )
    parser.add_argument(
        "--end", type=date.fromisoformat, help="YYYY-MM-DD; default: today"
    )
    args = parser.parse_args()
    run(args.start, args.end)


if __name__ == "__main__":
    main()
