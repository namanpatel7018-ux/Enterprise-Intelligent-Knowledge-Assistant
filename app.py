"""Streamlit application entry point for the Enterprise Intelligent Knowledge Assistant.

Presentation and navigation bootstrap only. All business logic, validation, and
database access live in the `backend/` package.
"""

from __future__ import annotations

from typing import Callable, Dict

import streamlit as st

from backend.database.initialization import initialize_database
from config.settings import get_settings
from frontend.components.sidebar import render_sidebar
from frontend.views import (
    access_boundaries,
    dashboard,
    document_inventory,
    question_set,
    verification,
)

VIEW_REGISTRY: Dict[str, Callable[[], None]] = {
    "Dashboard": dashboard.render,
    "Document Inventory": document_inventory.render,
    "Access Boundaries": access_boundaries.render,
    "Representative Question Set": question_set.render,
    "Verification Report": verification.render,
}


def _load_styles() -> None:
    """Inject centralized CSS stylesheet if present."""
    styles_path = get_settings().styles_path
    if styles_path.exists():
        css = styles_path.read_text(encoding="utf-8")
        st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def _bootstrap() -> None:
    """Ensure required local directories and SQLite schema exist."""
    settings = get_settings()
    settings.ensure_directories()
    initialize_database(settings.database_path)


def main() -> None:
    """Configure page, bootstrap local storage, and dispatch selected view."""
    settings = get_settings()
    st.set_page_config(
        page_title=settings.app_name,
        layout="wide",
        initial_sidebar_state="expanded",
    )

    _bootstrap()
    _load_styles()

    selected_view = render_sidebar()
    renderer = VIEW_REGISTRY.get(selected_view, dashboard.render)
    renderer()


if __name__ == "__main__":
    main()
