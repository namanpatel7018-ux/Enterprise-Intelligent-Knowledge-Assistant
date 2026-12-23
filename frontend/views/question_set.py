"""Functional Representative Question Set view with CRUD, linking, and auditing."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from backend.models.document import AccessScope
from backend.models.question import (
    QuestionCategory,
    QuestionCreate,
    QuestionPriority,
    QuestionStatus,
    QuestionUpdate,
)
from backend.services.document_service import DocumentService
from backend.services.question_service import QuestionService
from frontend.components.header import render_page_header


def render() -> None:
    """Render the functional Representative Question Set view."""
    q_service = QuestionService()
    doc_service = DocumentService()
    all_docs = doc_service.list_documents(include_sample=True)
    doc_choices = {"None (No linked document)": None}
    for d in all_docs:
        doc_choices[f"{d.document_uid or f'DOC-{d.id:04d}'} — {d.title} [{d.access_scope}]"] = d.id

    render_page_header(
        title="Representative Question Set",
        subtitle=(
            "Create, edit, delete, link, and audit benchmark questions across permitted, "
            "unverified, restricted, and unanswerable categories."
        ),
        badge="Week 01 · Stage 2",
    )

    tab_list, tab_create, tab_manage = st.tabs(
        ["Question Set", "Add Question", "Edit / Delete Question"]
    )

    # --- TAB 1: SEARCH & FILTER ---
    with tab_list:
        f1, f2, f3, f4 = st.columns([2, 1.2, 1, 1.2])
        with f1:
            q_search = st.text_input("Search Questions", placeholder="Text, ID, or source doc")
        with f2:
            cat_filter = st.selectbox(
                "Category",
                options=["All", *[c.value for c in QuestionCategory]],
            )
        with f3:
            status_filter = st.selectbox(
                "Status",
                options=["All", *[s.value for s in QuestionStatus]],
            )
        with f4:
            scope_filter = st.selectbox(
                "Access Scope",
                options=["All", *[s.value for s in AccessScope]],
                key="q_scope_filter",
            )

        include_sample = st.checkbox("Include SAMPLE questions", value=True, key="q_sample")
        questions = q_service.search_questions(
            query=q_search,
            category=cat_filter,
            status=status_filter,
            access_scope=scope_filter,
            include_sample=include_sample,
        )
        audits_map = {a["question_id"]: a for a in q_service.audit_question_sources()}

        if not questions:
            st.info("No representative questions match the current filters.")
        else:
            df = pd.DataFrame(
                [
                    {
                        "ID": q.question_uid or f"QST-{q.id:04d}",
                        "Question": q.question_text,
                        "Category": q.category,
                        "Source Document": q.target_document_ref or "None",
                        "Scope": q.expected_access_scope,
                        "Status": q.status,
                        "Refusal": "Yes" if q.expects_refusal else "No",
                        "Audit Flags": ", ".join(audits_map.get(q.id, {}).get("flags", [])) or "OK",
                        "Created": q.created_at[:10],
                        "Sample": "SAMPLE" if q.is_sample else "Enterprise",
                    }
                    for q in questions
                ]
            )
            st.dataframe(df, width="stretch", hide_index=True)

    # --- TAB 2: CREATE ---
    with tab_create:
        st.caption("Do not fabricate company policies. Mark illustrative items as **SAMPLE**.")
        with st.form("add_question_form", clear_on_submit=True):
            question_text = st.text_area(
                "Question Text *",
                placeholder="Enter a representative question...",
                max_chars=1000,
            )
            c1, c2, c3 = st.columns(3)
            with c1:
                category = st.selectbox(
                    "Category",
                    options=[c.value for c in QuestionCategory],
                )
            with c2:
                priority = st.selectbox(
                    "Priority",
                    options=[p.value for p in QuestionPriority],
                    index=1,
                )
            with c3:
                status = st.selectbox(
                    "Verification Status",
                    options=[s.value for s in QuestionStatus],
                    index=1,
                )

            c4, c5 = st.columns(2)
            with c4:
                expected_scope = st.selectbox(
                    "Expected Access Scope",
                    options=[s.value for s in AccessScope],
                )
                linked_doc_label = st.selectbox(
                    "Link Registered Document (Optional)",
                    options=list(doc_choices.keys()),
                )
            with c5:
                target_doc_ref = st.text_input(
                    "Expected Source Reference (Optional)",
                    placeholder="Auto-filled if linked to a registered document",
                )
                expects_refusal = st.checkbox("Expects Refusal (Unauthorized / Out-of-scope)")
                is_sample = st.checkbox("Mark as SAMPLE question", value=False)

            expected_answer = st.text_area(
                "Expected Answer / Evaluation Notes (Optional)",
                max_chars=1500,
            )
            notes = st.text_area("Additional Notes (Optional)", max_chars=1000)
            submitted = st.form_submit_button("Add Question")

        if submitted:
            try:
                payload = QuestionCreate(
                    question_text=question_text,
                    category=QuestionCategory(category),
                    priority=QuestionPriority(priority),
                    status=QuestionStatus(status),
                    expected_access_scope=expected_scope,
                    target_document_id=doc_choices[linked_doc_label],
                    target_document_ref=target_doc_ref or None,
                    expected_answer_notes=expected_answer or None,
                    expects_refusal=expects_refusal,
                    is_sample=is_sample,
                    notes=notes or None,
                )
                record = q_service.register_question(payload)
                st.success(f"Added **{record.question_uid}** (`{record.category}`, `{record.status}`).")
            except Exception as exc:
                st.error(f"Validation failed: {exc}")

    # --- TAB 3: EDIT / DELETE ---
    with tab_manage:
        all_questions = q_service.list_questions(include_sample=True)
        if not all_questions:
            st.info("No questions available to edit or delete yet.")
        else:
            q_options = {
                f"{q.question_uid or f'QST-{q.id:04d}'} — {q.question_text[:60]}": q.id
                for q in all_questions
            }
            selected_label = st.selectbox("Select Question", options=list(q_options.keys()))
            selected_q = q_service.get_question(q_options[selected_label])

            if selected_q is not None:
                with st.form(f"edit_q_{selected_q.id}"):
                    eq_text = st.text_area("Question Text", value=selected_q.question_text)
                    e1, e2, e3 = st.columns(3)
                    cat_vals = [c.value for c in QuestionCategory]
                    stat_vals = [s.value for s in QuestionStatus]
                    scope_vals = [s.value for s in AccessScope]
                    with e1:
                        eq_cat = st.selectbox(
                            "Category",
                            options=cat_vals,
                            index=cat_vals.index(str(selected_q.category))
                            if str(selected_q.category) in cat_vals
                            else 0,
                        )
                    with e2:
                        eq_status = st.selectbox(
                            "Status",
                            options=stat_vals,
                            index=stat_vals.index(str(selected_q.status))
                            if str(selected_q.status) in stat_vals
                            else 1,
                        )
                    with e3:
                        eq_scope = st.selectbox(
                            "Expected Scope",
                            options=scope_vals,
                            index=scope_vals.index(str(selected_q.expected_access_scope))
                            if str(selected_q.expected_access_scope) in scope_vals
                            else 0,
                        )
                    eq_answer = st.text_area(
                        "Expected Answer / Evaluation Notes",
                        value=selected_q.expected_answer_notes or "",
                    )
                    eq_refusal = st.checkbox("Expects Refusal", value=selected_q.expects_refusal)
                    save_q = st.form_submit_button("Save Question Changes")

                if save_q:
                    try:
                        updated = q_service.update_question(
                            selected_q.id,
                            QuestionUpdate(
                                question_text=eq_text,
                                category=QuestionCategory(eq_cat),
                                status=QuestionStatus(eq_status),
                                expected_access_scope=eq_scope,
                                expected_answer_notes=eq_answer or None,
                                expects_refusal=eq_refusal,
                            ),
                        )
                        if updated:
                            st.success(f"Updated {updated.question_uid}.")
                            st.rerun()
                    except Exception as exc:
                        st.error(f"Could not update question: {exc}")

                st.divider()
                confirm_delete = st.checkbox(
                    f"Confirm deletion of {selected_q.question_uid}",
                    key=f"confirm_del_{selected_q.id}",
                )
                if st.button("Delete Question", disabled=not confirm_delete, key=f"del_q_{selected_q.id}"):
                    if q_service.delete_question(selected_q.id):
                        st.warning(f"Deleted {selected_q.question_uid}.")
                        st.rerun()
