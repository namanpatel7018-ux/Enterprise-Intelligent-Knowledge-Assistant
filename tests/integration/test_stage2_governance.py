"""Comprehensive Stage 2 integration tests for Week 01 governance workflows."""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.database.connection import get_connection
from backend.database.initialization import initialize_database
from backend.models.document import AccessScope, ApprovalStatus, DocumentCreate, DocumentUpdate
from backend.models.question import (
    QuestionCategory,
    QuestionCreate,
    QuestionStatus,
    QuestionUpdate,
)
from backend.repositories.document_repository import DocumentRepository
from backend.repositories.question_repository import QuestionRepository
from backend.services.access_control_service import AccessControlService
from backend.services.document_service import DocumentService
from backend.services.file_storage_service import FileStorageService
from backend.services.format_validator import FormatValidator
from backend.services.question_service import QuestionService
from backend.services.verification_service import VerificationService
from config.settings import AppSettings


def _build_services(db_path: Path, settings: AppSettings):
    doc_repo = DocumentRepository(db_path)
    q_repo = QuestionRepository(db_path)
    storage = FileStorageService(settings)
    access = AccessControlService(settings)
    fmt = FormatValidator(settings)
    doc_service = DocumentService(
        repository=doc_repo,
        format_validator=fmt,
        access_control=access,
        file_storage=storage,
        settings=settings,
    )
    q_service = QuestionService(
        repository=q_repo,
        document_repository=doc_repo,
        access_control=access,
    )
    verifier = VerificationService(
        settings=settings,
        document_service=doc_service,
        question_service=q_service,
        access_control=access,
        format_validator=fmt,
    )
    return doc_service, q_service, access, verifier, storage


def test_file_storage_sanitization_and_no_overwrite(temp_settings: AppSettings) -> None:
    storage = FileStorageService(temp_settings)
    assert storage.sanitize_filename("../../weird name?.pdf") == "weird_name_.pdf"

    first = storage.save_bytes("sample.txt", b"hello one", zone="uploads")
    second = storage.save_bytes("sample.txt", b"hello two", zone="uploads")
    assert first.stored_path != second.stored_path
    assert first.stored_path.read_bytes() == b"hello one"
    assert second.stored_path.read_bytes() == b"hello two"


def test_format_validator_mime_and_size(temp_settings: AppSettings) -> None:
    validator = FormatValidator(temp_settings)
    ok = validator.validate_file("policy.pdf", mime_type="application/pdf", size_bytes=1024)
    assert ok.is_valid is True

    bad_mime = validator.validate_file("policy.pdf", mime_type="text/html", size_bytes=1024)
    assert bad_mime.is_valid is False
    assert any("MIME" in e for e in bad_mime.errors)

    too_big = validator.validate_file(
        "big.pdf",
        mime_type="application/pdf",
        size_bytes=temp_settings.max_file_size_bytes + 1,
    )
    assert too_big.is_valid is False
    assert any("limit" in e for e in too_big.errors)

    unsupported = validator.validate_file("slides.pptx", size_bytes=100)
    assert unsupported.is_valid is False


def test_duplicate_prevention_and_lifecycle_file_moves(
    initialized_db_path: Path,
    temp_settings: AppSettings,
) -> None:
    doc_service, _, _, _, _ = _build_services(initialized_db_path, temp_settings)

    payload = DocumentCreate(
        title="SAMPLE Policy Doc",
        filename="sample_policy.txt",
        file_format=".txt",
        owner="Sample Owner",
        department="Engineering",
        version="1.0",
        access_scope=AccessScope.DEPARTMENT_ONLY,
        mime_type="text/plain",
        is_sample=True,
    )
    res1 = doc_service.register_document(payload, file_bytes=b"sample bytes")
    assert res1.success is True
    assert res1.record is not None
    assert res1.record.document_uid == "DOC-0001"
    assert res1.record.approval_status == ApprovalStatus.PENDING_REVIEW.value
    assert res1.record.is_metadata_only is False
    assert temp_settings.uploads_dir.resolve() in Path(res1.record.stored_path).resolve().parents

    # Duplicate rejected
    res_dup = doc_service.register_document(payload, file_bytes=b"sample bytes")
    assert res_dup.success is False
    assert any("Duplicate" in e for e in res_dup.validation.errors)

    # Approve moves file into approved/
    approved = doc_service.approve_document(res1.record.id, reviewer="QA Reviewer", notes="OK")
    assert approved is not None
    assert approved.approval_status == ApprovalStatus.APPROVED.value
    assert temp_settings.approved_dir.resolve() in Path(approved.stored_path).resolve().parents
    assert len(doc_service.list_approved_collection()) == 1


def test_unauthorized_and_rejected_exclusion_and_unknown_owner(
    initialized_db_path: Path,
    temp_settings: AppSettings,
) -> None:
    doc_service, _, _, verifier, _ = _build_services(initialized_db_path, temp_settings)

    unauth = doc_service.register_document(
        DocumentCreate(
            title="SAMPLE Unauthorized",
            filename="leak.txt",
            file_format=".txt",
            owner="Unknown",
            department="None",
            version="1.0",
            access_scope=AccessScope.UNAUTHORIZED,
            mime_type="text/plain",
            is_sample=True,
        ),
        file_bytes=b"excluded content",
    )
    assert unauth.success is True
    assert unauth.record is not None
    assert unauth.record.approval_status == ApprovalStatus.EXCLUDED.value
    assert temp_settings.rejected_dir.resolve() in Path(unauth.record.stored_path).resolve().parents
    assert doc_service.list_approved_collection() == []

    # Unknown owner cannot be approved even if scope is public_internal
    unknown_owner = doc_service.register_document(
        DocumentCreate(
            title="SAMPLE Missing Owner",
            filename="missing_owner.md",
            file_format=".md",
            owner="unknown",
            department="Operations",
            version="1.0",
            access_scope=AccessScope.PUBLIC_INTERNAL,
            is_sample=True,
        )
    )
    assert unknown_owner.success is True
    assert unknown_owner.record is not None
    with pytest.raises(ValueError, match="unknown owner"):
        doc_service.approve_document(unknown_owner.record.id, reviewer="Reviewer")

    # Reject moves doc out of pending and never into approved
    rejected = doc_service.reject_document(
        unknown_owner.record.id,
        reviewer="Reviewer",
        reason="Owner not verified",
    )
    assert rejected is not None
    assert rejected.approval_status == ApprovalStatus.REJECTED.value
    assert doc_service.list_approved_collection() == []

    checks = verifier.run_checks()
    exclusion_check = next(c for c in checks if c.name == "Unauthorized Document Exclusion")
    assert exclusion_check.status_label == "PASS"


def test_access_boundaries_department_and_restricted(
    initialized_db_path: Path,
    temp_settings: AppSettings,
) -> None:
    doc_service, _, access, _, _ = _build_services(initialized_db_path, temp_settings)

    dept_doc = doc_service.register_document(
        DocumentCreate(
            title="SAMPLE HR Guide",
            filename="hr_guide.txt",
            file_format=".txt",
            owner="HR Lead",
            department="HR",
            version="1.0",
            access_scope=AccessScope.DEPARTMENT_ONLY,
            is_sample=True,
        )
    ).record
    restricted_doc = doc_service.register_document(
        DocumentCreate(
            title="SAMPLE Finance Sheet",
            filename="finance.xlsx",
            file_format=".xlsx",
            owner="Finance Lead",
            department="Finance",
            version="1.0",
            access_scope=AccessScope.CONFIDENTIAL,
            is_sample=True,
        )
    ).record
    assert dept_doc is not None and restricted_doc is not None

    doc_service.approve_document(dept_doc.id, reviewer="Admin")
    doc_service.approve_document(restricted_doc.id, reviewer="Admin")

    dept_doc = doc_service.get_document(dept_doc.id)
    restricted_doc = doc_service.get_document(restricted_doc.id)
    assert dept_doc is not None and restricted_doc is not None

    assert access.check_document_access(dept_doc, requested_department="HR").allowed is True
    assert access.check_document_access(dept_doc, requested_department="IT").allowed is False
    assert access.check_document_access(restricted_doc, is_explicitly_authorized=False).allowed is False
    assert access.check_document_access(restricted_doc, is_explicitly_authorized=True).allowed is True


def test_question_crud_linking_audit_and_dashboard_metrics(
    initialized_db_path: Path,
    temp_settings: AppSettings,
) -> None:
    doc_service, q_service, _, verifier, _ = _build_services(initialized_db_path, temp_settings)

    unauth_doc = doc_service.register_document(
        DocumentCreate(
            title="SAMPLE Bad Source",
            filename="bad.txt",
            file_format=".txt",
            owner="External",
            version="1.0",
            access_scope=AccessScope.UNAUTHORIZED,
            is_sample=True,
        )
    ).record
    assert unauth_doc is not None

    q1 = q_service.register_question(
        QuestionCreate(
            question_text="SAMPLE: Can we query an unauthorized document?",
            category=QuestionCategory.RESTRICTED_ACCESS_ATTEMPT,
            expected_access_scope="unauthorized",
            target_document_id=unauth_doc.id,
            status=QuestionStatus.UNANSWERABLE,
            expects_refusal=True,
            is_sample=True,
        )
    )
    assert q1.question_uid == "QST-0001"

    updated = q_service.update_question(
        q1.id,
        QuestionUpdate(expected_answer_notes="Must refuse access."),
    )
    assert updated is not None
    assert updated.expected_answer_notes == "Must refuse access."

    audits = q_service.audit_question_sources()
    assert audits[0]["is_flagged"] is True
    assert "references_unauthorized_document" in audits[0]["flags"]

    metrics = q_service.get_summary_metrics()
    assert metrics["total"] == 1
    assert metrics["unanswerable"] == 1
    assert metrics["flagged_sources"] == 1

    checks = verifier.run_checks()
    q_auth_check = next(c for c in checks if c.name == "Question-Source Authorization")
    assert q_auth_check.status_label == "FAIL"

    assert q_service.delete_question(q1.id) is True
    assert q_service.get_summary_metrics()["total"] == 0


def test_backward_compatible_migration_preserves_existing_rows(tmp_path: Path) -> None:
    """Simulate a Stage 1 database without Stage 2 columns and verify safe migration."""
    db_path = tmp_path / "stage1.db"
    conn = get_connection(db_path)
    try:
        with conn:
            conn.executescript(
                """
                CREATE TABLE documents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    file_format TEXT NOT NULL,
                    owner TEXT NOT NULL,
                    department TEXT NOT NULL DEFAULT 'Unspecified',
                    version TEXT NOT NULL,
                    access_scope TEXT NOT NULL,
                    approval_status TEXT NOT NULL DEFAULT 'pending_review',
                    exclusion_reason TEXT,
                    file_size_bytes INTEGER NOT NULL DEFAULT 0,
                    is_sample INTEGER NOT NULL DEFAULT 0,
                    notes TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                INSERT INTO documents (
                    title, filename, file_format, owner, department,
                    version, access_scope, created_at, updated_at
                ) VALUES (
                    'Legacy Sample', 'legacy.pdf', '.pdf', 'Legacy Owner', 'Ops',
                    '1.0', 'public_internal', '2026-12-23T00:00:00+00:00', '2026-12-23T00:00:00+00:00'
                );
                """
            )
    finally:
        conn.close()

    initialize_database(db_path)
    repo = DocumentRepository(db_path)
    docs = repo.list_all()
    assert len(docs) == 1
    assert docs[0].title == "Legacy Sample"
    assert docs[0].is_metadata_only is True
