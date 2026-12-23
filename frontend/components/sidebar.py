"""Consistent enterprise sidebar navigation component."""

from __future__ import annotations

from typing import Tuple

import streamlit as st

from config.settings import get_settings

NAVIGATION_ITEMS: Tuple[str, ...] = (
    "Dashboard",
    "Document Inventory",
    "Access Boundaries",
    "Representative Question Set",
    "Verification Report",
)


def render_sidebar() -> str:
    """Render the sidebar navigation and return the selected view label."""
    settings = get_settings()

    with st.sidebar:
        st.markdown(f"### {settings.app_name}")
        st.caption(settings.app_subtitle)
        st.divider()

        selected = st.radio(
            label="Navigation",
            options=NAVIGATION_ITEMS,
            index=0,
            label_visibility="collapsed",
        )

        st.divider()
        st.markdown(
            f"""
            <div class="eka-sidebar-meta">
                <strong>Scope:</strong> {settings.current_week}<br>
                <strong>Version:</strong> {settings.app_version}<br>
                <strong>Storage:</strong> Local SQLite<br>
                <strong>Environment:</strong> {settings.environment.title()}
            </div>
            """,
            unsafe_allow_html=True,
        )

    return selected
