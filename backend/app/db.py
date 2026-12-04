import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

# Reads DATABASE_URL from backend/.env (never commit that file).
load_dotenv(Path(__file__).resolve().parents[1] / ".env")


class DatabaseConfigurationError(RuntimeError):
    """A configuration problem that is safe to explain without credentials."""


@lru_cache(maxsize=1)
def get_engine():
    # Delay configuration until a DB request so a bad URL cannot prevent startup.
    database_url = os.getenv("DATABASE_URL", "").strip()
    if not database_url:
        raise DatabaseConfigurationError(
            "DATABASE_URL is not set. Configure backend/.env and restart the backend."
        )
    if "[YOUR-PASSWORD]" in database_url:
        raise DatabaseConfigurationError(
            "Replace [YOUR-PASSWORD] in backend/.env with the database password."
        )
    try:
        url = make_url(database_url)
        if url.drivername not in ("postgres", "postgresql", "postgresql+psycopg2") or not url.host or not url.database:
            raise ValueError
        url.port  # Validate the port before constructing the engine.
    except (ArgumentError, ValueError):
        raise DatabaseConfigurationError(
            "DATABASE_URL must be a PostgreSQL connection URI. Copy it from Supabase Connect; URL-encode special characters in the password."
        ) from None

    # Use the installed psycopg2 driver for both common PostgreSQL URI prefixes.
    url = url.set(drivername="postgresql+psycopg2")
    if "sslmode" not in url.query:
        url = url.update_query_dict({"sslmode": "require"})
    return create_engine(
        url, pool_pre_ping=True, pool_timeout=5,
        connect_args={"connect_timeout": 5},
    )


def check_connection():
    """Run SELECT 1 against the Supabase Postgres database."""
    with get_engine().connect() as conn:
        conn.execute(text("SELECT 1"))
    return True
