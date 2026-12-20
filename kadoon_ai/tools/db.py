"""SQLite connection helper shared by all tools."""
import sqlite3
from contextlib import contextmanager

from kadoon_ai.config import DB_PATH


@contextmanager
def get_connection():
    """Open the database, commit on success, roll back on error, always close.

    Usage:
        with get_connection() as conn:
            conn.execute(...)
    """
    if not DB_PATH.exists():
        raise FileNotFoundError(
            f"Database not found at {DB_PATH}. Run: python -m scripts.seed_db"
        )
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # rows behave like dicts: row["price_sar"]
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()