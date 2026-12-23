"""Access Boundaries view displaying classifications, MIME rules, and policy checks."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from backend.services.access_control_service import AccessControlService
from backend.services.format_validator import FormatValidator
from frontend.components.header import render_page_header


def render() -> None:
    """Render the Access Boundaries view."""
    access_service = AccessControlService()
    format_validator = FormatValidator()

    render_page_header(
        title="Access Boundaries",
        subtitle="Document classifications, supported MIME/format policies, and exclusion rules.",
        badge="Week 01 · Governance",
    )

    st.info(
        "**Local Week 01 Limitation:** Access boundaries are enforced by backend policy validation "
        "using metadata and explicit authorization flags. Real enterprise user accounts, SSO, and "
        "identity authentication are not implemented in this local Week 01 version."
    )

    st.subheader("Document Access Scope Definitions")
    rules = access_service.get_boundary_rules()
    rules_df = pd.DataFrame(
        [
            {
                "Classification": rule.classification,
                "Scope Key": rule.scope,
                "Label": rule.label,
                "Description": rule.description,
                "Future RAG Eligible": "Yes (after approval)" if rule.allowed_for_rag_later else "No",
                "Owner Approval Required": "Yes" if rule.requires_owner_approval else "No",
            }
            for rule in rules
        ]
    )
    st.dataframe(rules_df, width="stretch", hide_index=True)

    st.subheader("Supported Formats & Accepted MIME Types")
    st.caption(
        "Important: Format acceptance means the file type is permitted for registration and storage. "
        "It does **not** mean text extraction or parsing is implemented yet."
    )
    fmt_df = pd.DataFrame(
        [
            {
                "Extension": ext,
                "Accepted MIME Types": ", ".join(format_validator.supported_mime_types.get(ext, ())),
                "Policy": "Supported (No Extraction Yet)",
            }
            for ext in format_validator.supported_formats
        ]
    )
    st.dataframe(fmt_df, width="stretch", hide_index=True)

    with st.expander("Explicitly Blocked Formats"):
        st.markdown(", ".join(f"`{ext}`" for ext in format_validator.blocked_formats))

    st.divider()
    st.subheader("Interactive Policy Check")
    c1, c2 = st.columns(2)
    with c1:
        test_filename = st.text_input("Test Filename or Extension", value="policy.pdf")
        test_mime = st.text_input("Optional MIME Type", value="application/pdf")
        result = format_validator.validate_file(test_filename, mime_type=test_mime or None)
        st.write(f"Format classification: **`{result.policy}`** (Valid: `{result.is_valid}`)")
        for err in result.errors:
            st.error(err)
    with c2:
        test_scope = st.selectbox("Test Access Scope", options=[r.scope for r in rules])
        evaluation = access_service.evaluate_scope(test_scope)
        st.write(
            f"Classification: **`{evaluation['classification']}`** — {evaluation['reason']}"
        )
