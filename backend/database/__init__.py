"""SQLite database connection and schema initialization package."""

from backend.database.connection import get_connection
from backend.database.initialization import initialize_database

__all__ = ["get_connection", "initialize_database"]
