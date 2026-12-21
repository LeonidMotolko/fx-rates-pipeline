import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv

load_dotenv()
SQL_DIR = Path(__file__).parent / "sql"


def get_connection() -> psycopg.Connection:
    return psycopg.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=os.getenv("POSTGRES_PORT", "5432"),
        dbname=_require("POSTGRES_DB"),
        user=_require("POSTGRES_USER"),
        password=_require("POSTGRES_PASSWORD"),
        connect_timeout=10,
    )


def _require(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Environment variable {name} is not set (see .env.example)")
    return value


def ensure_schema(
    conn: psycopg.Connection, sql_path: Path = SQL_DIR / "001_raw.sql"
) -> None:
    """Read the schema SQL file and execute it."""
    if not sql_path.is_file():
        raise FileNotFoundError(f"SQL file not found: {sql_path.resolve()}")

    sql_script = sql_path.read_text(encoding="utf-8")

    with conn.transaction(), conn.cursor() as cur:
        cur.execute(sql_script)
