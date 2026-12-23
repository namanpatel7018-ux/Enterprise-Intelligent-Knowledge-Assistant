"""Reusable KPI metric card row component."""

from __future__ import annotations

from html import escape
from typing import Mapping, Sequence

import streamlit as st


def render_metric_cards(metrics: Sequence[Mapping[str, object]]) -> None:
    """Render a responsive horizontal row of KPI summary cards.

    Each item should contain `label`, `value`, and optional `help`.
    """
    if not metrics:
        return

    columns = st.columns(len(metrics))
    for col, item in zip(columns, metrics):
        label = escape(str(item.get("label", "")))
        value = escape(str(item.get("value", "0")))
        help_text = escape(str(item.get("help", "")))
        help_html = f'<div class="eka-metric-help">{help_text}</div>' if help_text else ""
        with col:
            st.markdown(
                f"""
                <div class="eka-card">
                    <div class="eka-metric-label">{label}</div>
                    <div class="eka-metric-value">{value}</div>
                    {help_html}
                </div>
                """,
                unsafe_allow_html=True,
            )
