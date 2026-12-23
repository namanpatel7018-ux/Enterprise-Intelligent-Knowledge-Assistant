"""Shared pytest fixtures using isolated temporary SQLite databases."""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.database.initialization import initialize_database
from config.settings import AppSettings


@pytest.fixture()
def temp_settings(tmp_path: Path) -> AppSettings:
    """Provide an isolated AppSettings instance pointing to tmp_path."""
    settings = AppSettings(
        base_dir=tmp_path,
        data_dir=tmp_path / "data",
        database_dir=tmp_path / "data" / "database",
        database_path=tmp_path / "data" / "database" / "test_knowledge.db",
        uploads_dir=tmp_path / "data" / "uploads",
        approved_dir=tmp_path / "data" / "approved",
        rejected_dir=tmp_path / "data" / "rejected",
        sample_dir=tmp_path / "data" / "sample",
    )
    settings.ensure_directories()
    return settings


@pytest.fixture()
def initialized_db_path(temp_settings: AppSettings) -> Path:
    """Initialize and return the path to a temporary SQLite database."""
    initialize_database(temp_settings.database_path)
    return temp_settings.database_path
