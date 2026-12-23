"""Verification Report view showing live Week 01 governance readiness checks."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from backend.services.verification_service import VerificationService
from frontend.components.header import render_page_header
from frontend.components.metrics import render_metric_cards


def render() -> None:
    """Render the Verification Report view."""
    service = VerificationService()
    checks = service.run_checks()

    pass_count = sum(1 for c in checks if c.status_label == "PASS")
    warn_count = sum(1 for c in checks if c.status_label == "WARNING")
    pending_count = sum(1 for c in checks if c.status_label == "PENDING")
    fail_count = sum(1 for c in checks if c.status_label == "FAIL")

    overall = checks[-1] if checks else None

    render_page_header(
        title="Verification Report",
        subtitle="Non-destructive governance checks with PASS, WARNING, PENDING, and FAIL statuses.",
        badge="Week 01 · Stage 2",
    )

    render_metric_cards(
        [
            {"label": "PASS", "value": pass_count},
            {"label": "WARNING", "value": warn_count},
            {"label": "PENDING", "value": pending_count},
            {"label": "FAIL", "value": fail_count},
        ]
    )

    df = pd.DataFrame(
        [
            {
                "Check": check.name,
                "Status": check.status_label,
                "Details": check.details,
            }
            for check in checks
        ]
    )
    st.dataframe(df, width="stretch", hide_index=True)

    if overall:
        if overall.status_label == "PASS":
            st.success(f"**Overall Readiness: PASS** — {overall.details}")
        elif overall.status_label == "FAIL":
            st.error(f"**Overall Readiness: FAIL** — {overall.details}")
        elif overall.status_label == "WARNING":
            st.warning(f"**Overall Readiness: WARNING** — {overall.details}")
        else:
            st.info(f"**Overall Readiness: PENDING** — {overall.details}")
