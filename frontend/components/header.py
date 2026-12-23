"""Reusable page header component."""

from __future__ import annotations

from html import escape
from typing import Optional

import streamlit as st


def render_page_header(
    title: str,
    subtitle: str,
    badge: Optional[str] = None,
) -> None:
    """Render a consistent enterprise page header across all views."""
    badge_html = (
        f'<div class="eka-header-badge">{escape(badge)}</div>' if badge else ""
    )
    st.markdown(
        f"""
        <div class="eka-header">
            {badge_html}
            <h1 class="eka-header-title">{escape(title)}</h1>
            <p class="eka-header-subtitle">{escape(subtitle)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
