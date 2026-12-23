"""Safe SQLite connection helper with foreign keys and row mapping."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Optional

from config.settings import get_settings


def get_connection(db_path: Optional[Path] = None) -> sqlite3.Connection:
    """Open a configured SQLite connection to the local database file.

    Creates parent directories if they do not yet exist.
    """
    target_path = Path(db_path) if db_path is not None else get_settings().database_path
    target_path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(target_path), timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn
