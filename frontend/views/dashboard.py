"""Dashboard view displaying live SQLite metrics for Week 01 governance."""

from __future__ import annotations

import streamlit as st

from backend.services.document_service import DocumentService
from backend.services.question_service import QuestionService
from config.settings import get_settings
from frontend.components.header import render_page_header
from frontend.components.metrics import render_metric_cards


def render() -> None:
    """Render the main Week 01 Dashboard view connected to SQLite."""
    settings = get_settings()
    doc_service = DocumentService()
    q_service = QuestionService()

    doc_summary = doc_service.get_summary_metrics()
    q_summary = q_service.get_summary_metrics()

    render_page_header(
        title="Overview Dashboard",
        subtitle="Live document governance and access boundary metrics from local SQLite.",
        badge=f"{settings.current_week} · Stage 2",
    )

    render_metric_cards(
        [
            {
                "label": "Total Documents",
                "value": doc_summary["total"],
                "help": "Registered in inventory",
            },
            {
                "label": "Approved Documents",
                "value": doc_summary["approved"],
                "help": "Available for future stages",
            },
            {
                "label": "Pending Review",
                "value": doc_summary["pending_review"],
                "help": "Never auto-approved",
            },
            {
                "label": "Rejected / Excluded",
                "value": doc_summary["rejected"] + doc_summary["excluded"],
                "help": f"{doc_summary['unauthorized']} unauthorized",
            },
        ]
    )

    render_metric_cards(
        [
            {
                "label": "Unauthorized Scope",
                "value": doc_summary["unauthorized"],
                "help": "Automatically excluded",
            },
            {
                "label": "Representative Questions",
                "value": q_summary["total"],
                "help": "Evaluation set total",
            },
            {
                "label": "Permitted-Source Questions",
                "value": q_summary["permitted_sources"],
                "help": "Marked answerable",
            },
            {
                "label": "Unanswerable Questions",
                "value": q_summary["unanswerable"],
                "help": "Retained for evaluation",
            },
        ]
    )

    col_left, col_right = st.columns(2)
    with col_left:
        st.subheader("Document Lifecycle")
        st.markdown(
            """
            - `PENDING REVIEW → APPROVED` (moved to `data/approved/`)
            - `PENDING REVIEW → REJECTED` (moved to `data/rejected/`)
            - `UNAUTHORIZED → EXCLUDED` (never enters `data/approved/`)
            """
        )

    with col_right:
        st.subheader("Supported File Formats")
        st.write(", ".join(f"`{fmt}`" for fmt in settings.supported_formats))
        st.caption(
            "Note: Format acceptance validates extensions, MIME types, and file size only. "
            "Text extraction is intentionally deferred to future weeks."
        )

    if doc_summary["total"] == 0 and int(q_summary["total"]) == 0:
        st.info(
            "The local SQLite database is initialized and currently empty. "
            "No fake company records have been preloaded. Use **Document Inventory** and "
            "**Representative Question Set** to register real or clearly labeled `SAMPLE` records."
        )
