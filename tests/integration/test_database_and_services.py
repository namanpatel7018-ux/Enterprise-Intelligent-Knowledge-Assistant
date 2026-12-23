"""Integration tests for SQLite initialization, repositories, and services."""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.database.connection import get_connection
from backend.database.initialization import initialize_database
from backend.models.document import AccessScope, ApprovalStatus, DocumentCreate
from backend.models.question import QuestionCategory, QuestionCreate
from backend.repositories.document_repository import DocumentRepository
from backend.repositories.question_repository import QuestionRepository
from backend.services.document_service import DocumentService
from backend.services.question_service import QuestionService
from backend.services.verification_service import VerificationService
from config.settings import AppSettings


def test_database_initializes_idempotently(temp_settings: AppSettings) -> None:
    db_path = temp_settings.database_path
    initialize_database(db_path)
    initialize_database(db_path)  # Must be safe to run multiple times
    assert db_path.exists()

    conn = get_connection(db_path)
    try:
        tables = {
            row["name"]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        assert {"documents", "questions", "schema_metadata"}.issubset(tables)
    finally:
        conn.close()


def test_document_service_workflow_and_exclusion(
    initialized_db_path: Path,
    temp_settings: AppSettings,
) -> None:
    repo = DocumentRepository(initialized_db_path)
    service = DocumentService(repository=repo, settings=temp_settings)

    permitted = service.register_document(
        DocumentCreate(
            title="SAMPLE Handbook",
            filename="sample_handbook.pdf",
            file_format=".pdf",
            owner="HR Sample",
            version="1.0",
            access_scope=AccessScope.PUBLIC_INTERNAL,
            is_sample=True,
        )
    )
    assert permitted.success is True
    assert permitted.record is not None
    assert permitted.record.approval_status == ApprovalStatus.PENDING_REVIEW.value

    unauthorized = service.register_document(
        DocumentCreate(
            title="SAMPLE Unauthorized File",
            filename="unauth.pdf",
            file_format=".pdf",
            owner="Unknown",
            version="1.0",
            access_scope=AccessScope.UNAUTHORIZED,
            is_sample=True,
        )
    )
    assert unauthorized.success is True
    assert unauthorized.record is not None
    assert unauthorized.record.approval_status == ApprovalStatus.EXCLUDED.value

    with pytest.raises(ValueError, match="unauthorized"):
        service.update_document_status(
            unauthorized.record.id,
            ApprovalStatus.APPROVED,
        )

    approved = service.update_document_status(
        permitted.record.id,
        ApprovalStatus.APPROVED,
    )
    assert approved is not None
    assert approved.approval_status == ApprovalStatus.APPROVED.value


def test_question_repository_and_service(initialized_db_path: Path) -> None:
    repo = QuestionRepository(initialized_db_path)
    service = QuestionService(repository=repo)

    record = service.register_question(
        QuestionCreate(
            question_text="SAMPLE: Which document formats are allowed?",
            category=QuestionCategory.POLICY_LOOKUP,
            expected_access_scope="public_internal",
            is_sample=True,
        )
    )
    assert record.id > 0
    assert len(service.list_questions()) == 1
    assert service.get_summary_metrics()["total"] == 1


def test_verification_service_passes_on_empty_initialized_db(
    initialized_db_path: Path,
    temp_settings: AppSettings,
) -> None:
    doc_service = DocumentService(
        repository=DocumentRepository(initialized_db_path),
        settings=temp_settings,
    )
    q_service = QuestionService(repository=QuestionRepository(initialized_db_path))
    verifier = VerificationService(
        settings=temp_settings,
        document_service=doc_service,
        question_service=q_service,
    )

    checks = verifier.run_checks()
    failed = [c for c in checks if c.status_label == "FAIL"]
    assert failed == []
