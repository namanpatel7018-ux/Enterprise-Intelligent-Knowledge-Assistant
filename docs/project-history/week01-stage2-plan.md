# Feature Plan: Week 01 Stage 2 — Functional Document Governance

> **Archived from:** `.agents/plans/week01-stage2-plan.md` during Week 01 cleanup.  
> **Note:** Checkboxes below reflect the historical draft snapshot; Stage 2 implementation and Stage 3 acceptance tests were subsequently completed and verified (31 pytest tests passing before cleanup hardening).

- **Status**: Archived (Completed)
- **Created**: 2026-12-23
- **Strategy**: PRESERVE -> INSPECT -> EXTEND -> TEST -> VERIFY

## Tasks
- [x] Inspect existing structure, DB state, `config/settings.py`, models, repos, services, views, tests
- [x] Extend `config/settings.py` with MIME types, governance scope labels, and storage rules
- [x] Extend `backend/models/document.py` and `backend/models/question.py` (preserve existing enums & tests)
- [x] Add backward-compatible SQLite schema migrations & `governance_audit_log` table
- [x] Add `backend/services/file_storage_service.py` and extend `format_validator.py`
- [x] Extend `DocumentRepository`, `QuestionRepository`, `AccessControlService`, `DocumentService`, `QuestionService`, `VerificationService`
- [x] Upgrade all 5 Streamlit views with working search/filter/CRUD/approval workflows
- [x] Extend unit and integration tests across all Stage 2 requirements
- [x] Run pytest, DB migration check, import check, and AppTest verification *(Live Chrome browser check remained unavailable due to remote debugging disabled.)*
