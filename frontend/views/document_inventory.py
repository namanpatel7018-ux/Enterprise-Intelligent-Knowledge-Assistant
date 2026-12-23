"""Functional Document Inventory view with upload, search, filter, edit, and approval."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from backend.models.document import AccessScope, ApprovalStatus, DocumentCreate, DocumentUpdate
from backend.services.access_control_service import AccessControlService
from backend.services.document_service import DocumentService
from config.settings import get_settings
from frontend.components.header import render_page_header


def _build_dataframe(records, access_service: AccessControlService) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "ID": r.document_uid or f"DOC-{r.id:04d}",
                "Document Name": r.title,
                "Owner": r.owner,
                "Department": r.department,
                "Format": r.file_format,
                "Version": r.version,
                "Classification": access_service.classify_scope(str(r.access_scope)),
                "Access Scope": r.access_scope,
                "Status": r.approval_status,
                "Collection": "Metadata Draft" if r.is_metadata_only else "File Collected",
                "Registered": r.created_at[:10],
                "Sample": "SAMPLE" if r.is_sample else "Enterprise",
            }
            for r in records
        ]
    )


def render() -> None:
    """Render the functional Document Inventory view."""
    settings = get_settings()
    service = DocumentService()
    access_service = AccessControlService()

    render_page_header(
        title="Document Inventory",
        subtitle=(
            "Register, upload, search, filter, edit, approve, or reject enterprise documents. "
            "No document is auto-approved."
        ),
        badge="Week 01 · Stage 2",
    )

    tab_inventory, tab_register, tab_manage, tab_approved = st.tabs(
        [
            "All Registered Documents",
            "Register & Upload",
            "Metadata & Approval Workflow",
            "Approved Collection",
        ]
    )

    # --- TAB 1: SEARCH & FILTER ---
    with tab_inventory:
        f1, f2, f3, f4, f5 = st.columns([2, 1, 1, 1.2, 1.2])
        with f1:
            search_query = st.text_input("Search by Name or ID", placeholder="e.g., DOC-0001 or Policy")
        with f2:
            fmt_filter = st.selectbox("Format", options=["All", *settings.supported_formats])
        with f3:
            owner_filter = st.text_input("Owner Filter", placeholder="Owner name")
        with f4:
            scope_filter = st.selectbox(
                "Access Scope",
                options=["All", *[s.value for s in AccessScope]],
            )
        with f5:
            status_filter = st.selectbox(
                "Approval Status",
                options=["All", *[s.value for s in ApprovalStatus]],
            )

        include_sample = st.checkbox("Include SAMPLE records", value=True, key="inv_sample")
        records = service.search_documents(
            query=search_query,
            file_format=fmt_filter,
            owner=owner_filter,
            access_scope=scope_filter,
            approval_status=status_filter,
            include_sample=include_sample,
        )

        if not records:
            st.info("No documents match the current filters.")
        else:
            st.dataframe(
                _build_dataframe(records, access_service),
                width="stretch",
                hide_index=True,
            )
            st.caption(f"Showing {len(records)} document(s).")

    # --- TAB 2: REGISTER & UPLOAD ---
    with tab_register:
        st.caption(
            "Uploaded files are stored safely in `data/uploads/` as `pending_review` "
            "(or `data/rejected/` if `unauthorized`). "
            "Metadata-only records without a file are clearly marked as **Metadata Draft**."
        )
        with st.form("register_document_form", clear_on_submit=True):
            uploaded_file = st.file_uploader(
                "Original Document File (Optional — leave empty for Metadata Draft)",
                type=[ext.lstrip(".") for ext in settings.supported_formats],
            )
            col1, col2 = st.columns(2)
            with col1:
                title = st.text_input("Document Name *", placeholder="e.g., Information Security Policy")
                filename_override = st.text_input(
                    "Filename (used if no file uploaded)",
                    placeholder="e.g., security_policy.pdf",
                )
                file_format = st.selectbox("File Format *", options=settings.supported_formats)
                version = st.text_input("Version *", value="1.0")
            with col2:
                owner = st.text_input("Document Owner *", placeholder="e.g., Security Team")
                department = st.text_input("Department / Team *", value="Unspecified")
                access_scope = st.selectbox(
                    "Access Scope *",
                    options=[scope.value for scope in AccessScope],
                )
                original_location = st.text_input(
                    "Original File Location (Optional)",
                    placeholder="e.g., SharePoint / Local Archive Path",
                )

            authorization_note = st.text_input(
                "Explicit Authorization Info (recommended for department/restricted docs)"
            )
            notes = st.text_area("Description / Notes", max_chars=1000)
            is_sample = st.checkbox("Mark as SAMPLE data (not a real company document)", value=False)
            submitted = st.form_submit_button("Register Document")

        if submitted:
            try:
                file_bytes = None
                mime_type = None
                effective_filename = filename_override.strip()
                effective_format = file_format

                if uploaded_file is not None:
                    file_bytes = uploaded_file.getvalue()
                    mime_type = uploaded_file.type or None
                    effective_filename = uploaded_file.name
                    suffix = Path(uploaded_file.name).suffix.lower()
                    if suffix:
                        effective_format = suffix

                if not effective_filename:
                    st.error("Provide a filename or upload a document file.")
                else:
                    payload = DocumentCreate(
                        title=title,
                        filename=effective_filename,
                        file_format=effective_format,
                        owner=owner,
                        department=department,
                        version=version,
                        access_scope=AccessScope(access_scope),
                        mime_type=mime_type,
                        authorization_note=authorization_note or None,
                        original_file_location=original_location or effective_filename,
                        is_sample=is_sample,
                        notes=notes or None,
                    )
                    result = service.register_document(payload, file_bytes=file_bytes)
                    if result.success and result.record:
                        st.success(
                            f"Registered **{result.record.document_uid}** "
                            f"('{result.record.title}') with status `{result.record.approval_status}`."
                        )
                        for warning in result.validation.warnings:
                            st.warning(warning)
                    else:
                        for err in result.validation.errors:
                            st.error(err)
            except Exception as exc:
                st.error(f"Validation failed: {exc}")

    # --- TAB 3: INSPECT, EDIT, APPROVE, REJECT ---
    with tab_manage:
        all_docs = service.list_documents(include_sample=True)
        if not all_docs:
            st.info("No registered documents available to inspect or review yet.")
        else:
            options = {
                f"{d.document_uid or f'DOC-{d.id:04d}'} — {d.title} [{d.approval_status}]": d.id
                for d in all_docs
            }
            selected_label = st.selectbox("Select Document", options=list(options.keys()))
            selected_doc = service.get_document(options[selected_label])

            if selected_doc is not None:
                c1, c2 = st.columns(2)
                with c1:
                    st.markdown("**Metadata Summary**")
                    st.write(f"- **Document ID:** `{selected_doc.document_uid}`")
                    st.write(f"- **Name:** {selected_doc.title}")
                    st.write(f"- **Filename:** `{selected_doc.filename}`")
                    st.write(f"- **Format / MIME:** `{selected_doc.file_format}` / `{selected_doc.mime_type or 'N/A'}`")
                    st.write(f"- **Owner / Dept:** {selected_doc.owner} / {selected_doc.department}")
                    st.write(f"- **Version:** `{selected_doc.version}`")
                    st.write(
                        f"- **Collection Type:** "
                        f"{'Metadata Draft (no file uploaded)' if selected_doc.is_metadata_only else 'File Collected'}"
                    )
                with c2:
                    st.markdown("**Governance & Decision Info**")
                    st.write(f"- **Classification:** `{access_service.classify_scope(str(selected_doc.access_scope))}`")
                    st.write(f"- **Access Scope:** `{selected_doc.access_scope}`")
                    st.write(f"- **Approval Status:** `{selected_doc.approval_status}`")
                    st.write(f"- **Original Location:** `{selected_doc.original_file_location or 'N/A'}`")
                    st.write(f"- **Stored Filename:** `{selected_doc.stored_filename or 'None'}`")
                    st.write(f"- **Decision By / At:** `{selected_doc.decision_by or 'Pending'}` / `{selected_doc.decision_at or 'N/A'}`")
                    if selected_doc.exclusion_reason:
                        st.warning(f"Exclusion / Rejection Reason: {selected_doc.exclusion_reason}")

                st.divider()
                col_edit, col_decision = st.columns(2)

                with col_edit:
                    st.subheader("Edit Permitted Metadata")
                    with st.form(f"edit_doc_{selected_doc.id}"):
                        e_title = st.text_input("Document Name", value=selected_doc.title)
                        e_owner = st.text_input("Owner", value=selected_doc.owner)
                        e_dept = st.text_input("Department", value=selected_doc.department)
                        e_version = st.text_input("Version", value=selected_doc.version)
                        scope_values = [s.value for s in AccessScope]
                        current_scope_idx = (
                            scope_values.index(str(selected_doc.access_scope))
                            if str(selected_doc.access_scope) in scope_values
                            else 0
                        )
                        e_scope = st.selectbox("Access Scope", options=scope_values, index=current_scope_idx)
                        e_auth = st.text_input("Authorization Note", value=selected_doc.authorization_note or "")
                        e_notes = st.text_area("Description / Notes", value=selected_doc.notes or "")
                        save_edit = st.form_submit_button("Save Metadata Changes")

                    if save_edit:
                        try:
                            updated = service.edit_document_metadata(
                                selected_doc.id,
                                DocumentUpdate(
                                    title=e_title,
                                    owner=e_owner,
                                    department=e_dept,
                                    version=e_version,
                                    access_scope=AccessScope(e_scope),
                                    authorization_note=e_auth or None,
                                    notes=e_notes or None,
                                ),
                            )
                            if updated:
                                st.success(f"Updated metadata for {updated.document_uid} (status: `{updated.approval_status}`).")
                                st.rerun()
                        except Exception as exc:
                            st.error(f"Could not update metadata: {exc}")

                with col_decision:
                    st.subheader("Approval / Rejection Decision")
                    reviewer = st.text_input("Reviewer Name", key=f"rev_{selected_doc.id}", placeholder="e.g., Data Governance Lead")
                    decision_note = st.text_area("Decision Notes / Rejection Reason", key=f"note_{selected_doc.id}")
                    btn_a, btn_r = st.columns(2)
                    with btn_a:
                        if st.button("Approve Document", key=f"approve_{selected_doc.id}", type="primary"):
                            try:
                                approved = service.approve_document(
                                    selected_doc.id,
                                    reviewer=reviewer,
                                    notes=decision_note or "Approved during Week 01 review.",
                                )
                                if approved:
                                    st.success(f"Approved {approved.document_uid}.")
                                    st.rerun()
                            except Exception as exc:
                                st.error(str(exc))
                    with btn_r:
                        if st.button("Reject Document", key=f"reject_{selected_doc.id}"):
                            try:
                                rejected = service.reject_document(
                                    selected_doc.id,
                                    reviewer=reviewer,
                                    reason=decision_note,
                                )
                                if rejected:
                                    st.warning(f"Rejected {rejected.document_uid} and excluded from approved collection.")
                                    st.rerun()
                            except Exception as exc:
                                st.error(str(exc))

    # --- TAB 4: APPROVED COLLECTION ONLY ---
    with tab_approved:
        st.caption(
            "Strictly excludes `pending_review`, `rejected`, `excluded`, and `unauthorized` documents."
        )
        approved_docs = service.list_approved_collection(include_sample=True)
        if not approved_docs:
            st.info("No documents have been approved for future processing yet.")
        else:
            st.dataframe(
                _build_dataframe(approved_docs, access_service),
                width="stretch",
                hide_index=True,
            )
