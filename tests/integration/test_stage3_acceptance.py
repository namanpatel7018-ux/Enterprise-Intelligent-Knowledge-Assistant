"""Stage 3 acceptance audit tests covering security, formats, access, questions, and DB integrity."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import pytest

from backend.database.connection import get_connection
from backend.models.document import AccessScope, ApprovalStatus, DocumentCreate
from backend.models.question import QuestionCategory, QuestionCreate, QuestionStatus
from backend.repositories.document_repository import DocumentRepository
from backend.repositories.question_repository import QuestionRepository
from backend.services.access_control_service import AccessControlService
from backend.services.document_service import DocumentService
from backend.services.file_storage_service import FileStorageService
from backend.services.format_validator import FormatValidator
from backend.services.question_service import QuestionService
from backend.services.verification_service import VerificationService
from config.settings import AppSettings


def _make_ooxml_bytes(required_member: str) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(required_member, "<root/>")
    return buf.getvalue()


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
    return doc_service, q_service, access, verifier, storage, fmt


@pytest.mark.parametrize(
    ("ext", "mime", "content"),
    [
        (".pdf", "application/pdf", b"%PDF-1.4 synthetic test pdf"),
        (
            ".docx",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            _make_ooxml_bytes("word/document.xml"),
        ),
        (".txt", "text/plain", b"Synthetic plain text document."),
        (".md", "text/markdown", b"# Synthetic Markdown\n\nBody text."),
        (".csv", "text/csv", b"col_a,col_b\n1,2\n"),
        (
            ".xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            _make_ooxml_bytes("xl/workbook.xml"),
        ),
    ],
)
def test_all_six_supported_formats_upload_and_approve(
    initialized_db_path: Path,
    temp_settings: AppSettings,
    ext: str,
    mime: str,
    content: bytes,
) -> None:
    doc_service, _, _, _, _, _ = _build_services(initialized_db_path, temp_settings)

    res = doc_service.register_document(
        DocumentCreate(
            title=f"SYNTHETIC {ext.upper()} Doc",
            filename=f"synthetic{ext}",
            file_format=ext,
            owner="QA Team",
            department="QA",
            version="1.0",
            access_scope=AccessScope.PUBLIC_INTERNAL,
            mime_type=mime,
            is_sample=True,
        ),
        file_bytes=content,
    )
    assert res.success is True
    assert res.record is not None
    assert res.record.approval_status == ApprovalStatus.PENDING_REVIEW.value
    assert temp_settings.uploads_dir.resolve() in Path(res.record.stored_path).resolve().parents

    approved = doc_service.approve_document(res.record.id, reviewer="QA Lead", notes="Verified")
    assert approved is not None
    assert approved.approval_status == ApprovalStatus.APPROVED.value
    assert temp_settings.approved_dir.resolve() in Path(approved.stored_path).resolve().parents


def test_spoofed_content_signature_is_rejected(
    initialized_db_path: Path,
    temp_settings: AppSettings,
) -> None:
    doc_service, _, _, _, _, _ = _build_services(initialized_db_path, temp_settings)

    # Disguised text bytes pretending to be a PDF
    spoof_pdf = doc_service.register_document(
        DocumentCreate(
            title="SYNTHETIC Spoofed PDF",
            filename="fake.pdf",
            file_format=".pdf",
            owner="QA Team",
            version="1.0",
            mime_type="application/pdf",
            is_sample=True,
        ),
        file_bytes=b"NOT A REAL PDF FILE",
    )
    assert spoof_pdf.success is False
    assert any("PDF header" in e for e in spoof_pdf.validation.errors)

    # Binary NUL bytes disguised as TXT
    spoof_txt = doc_service.register_document(
        DocumentCreate(
            title="SYNTHETIC Binary TXT",
            filename="fake.txt",
            file_format=".txt",
            owner="QA Team",
            version="1.0",
            mime_type="text/plain",
            is_sample=True,
        ),
        file_bytes=b"MZ\x90\x00\x03\x00\x00\x00",
    )
    assert spoof_txt.success is False
    assert any("NUL bytes" in e for e in spoof_txt.validation.errors)

    # Fake ZIP pretending to be DOCX without word/document.xml
    bad_docx = doc_service.register_document(
        DocumentCreate(
            title="SYNTHETIC Bad DOCX",
            filename="fake.docx",
            file_format=".docx",
            owner="QA Team",
            version="1.0",
            is_sample=True,
        ),
        file_bytes=_make_ooxml_bytes("xl/workbook.xml"),
    )
    assert bad_docx.success is False
    assert any("word/document.xml" in e for e in bad_docx.validation.errors)


def test_file_storage_path_containment_and_traversal_block(
    temp_settings: AppSettings,
) -> None:
    storage = FileStorageService(temp_settings)
    saved = storage.save_bytes("..\\..\\evil/path.txt", b"safe content", zone="uploads")
    assert temp_settings.uploads_dir.resolve() in saved.stored_path.resolve().parents

    outside_file = temp_settings.base_dir / "outside.txt"
    outside_file.write_bytes(b"outside")
    with pytest.raises(ValueError, match="outside managed storage"):
        storage.move_to_zone(outside_file, "approved")


def test_all_six_question_categories_and_source_auditing(
    initialized_db_path: Path,
    temp_settings: AppSettings,
) -> None:
    doc_service, q_service, _, verifier, _, _ = _build_services(initialized_db_path, temp_settings)

    pub_doc = doc_service.register_document(
        DocumentCreate(
            title="SYNTHETIC Public Doc",
            filename="pub.txt",
            file_format=".txt",
            owner="Policy Team",
            department="General",
            version="1.0",
            access_scope=AccessScope.PUBLIC_INTERNAL,
            is_sample=True,
        ),
        file_bytes=b"synthetic public",
    ).record
    res_doc = doc_service.register_document(
        DocumentCreate(
            title="SYNTHETIC Restricted Doc",
            filename="res.txt",
            file_format=".txt",
            owner="Legal Team",
            department="Legal",
            version="1.0",
            access_scope=AccessScope.CONFIDENTIAL,
            is_sample=True,
        ),
        file_bytes=b"synthetic confidential",
    ).record
    unauth_doc = doc_service.register_document(
        DocumentCreate(
            title="SYNTHETIC Unauthorized Doc",
            filename="unauth.txt",
            file_format=".txt",
            owner="External",
            department="Unknown",
            version="1.0",
            access_scope=AccessScope.UNAUTHORIZED,
            is_sample=True,
        ),
        file_bytes=b"synthetic unauthorized",
    ).record
    assert pub_doc and res_doc and unauth_doc
    doc_service.approve_document(pub_doc.id, reviewer="Governance")
    doc_service.approve_document(res_doc.id, reviewer="Governance")

    categories_payloads = [
        (QuestionCategory.SINGLE_DOCUMENT, pub_doc.id, "public_internal", QuestionStatus.ANSWERABLE, False),
        (QuestionCategory.MULTI_DOCUMENT, pub_doc.id, "public_internal", QuestionStatus.UNVERIFIED, False),
        (QuestionCategory.POLICY_QUESTION, pub_doc.id, "public_internal", QuestionStatus.ANSWERABLE, False),
        (QuestionCategory.AMBIGUOUS, None, "department_only", QuestionStatus.UNVERIFIED, False),
        (QuestionCategory.NO_SUPPORTING_EVIDENCE, None, "public_internal", QuestionStatus.UNANSWERABLE, True),
        (QuestionCategory.RESTRICTED_ACCESS_ATTEMPT, res_doc.id, "confidential", QuestionStatus.UNANSWERABLE, True),
    ]
    for idx, (cat, doc_id, scope, status, refusal) in enumerate(categories_payloads, start=1):
        q_service.register_question(
            QuestionCreate(
                question_text=f"SYNTHETIC Q{idx}: {cat.value} test question?",
                category=cat,
                expected_access_scope=scope,
                target_document_id=doc_id,
                status=status,
                expects_refusal=refusal,
                is_sample=True,
            )
        )

    # Also reference an unauthorized document to ensure flagging triggers FAIL
    q_service.register_question(
        QuestionCreate(
            question_text="SYNTHETIC Q7: unauthorized reference check?",
            category=QuestionCategory.RESTRICTED_ACCESS_ATTEMPT,
            expected_access_scope="unauthorized",
            target_document_id=unauth_doc.id,
            status=QuestionStatus.UNANSWERABLE,
            expects_refusal=True,
            is_sample=True,
        )
    )

    audits = q_service.audit_question_sources()
    assert any("references_restricted_document" in a["flags"] for a in audits)
    assert any("references_unauthorized_document" in a["flags"] for a in audits)

    checks = verifier.run_checks()
    q_auth = next(c for c in checks if c.name == "Question-Source Authorization")
    assert q_auth.status_label == "FAIL"


def test_persistence_across_restart_and_audit_log_hygiene(
    initialized_db_path: Path,
    temp_settings: AppSettings,
) -> None:
    secret_marker = "DO_NOT_LOG_THIS_BODY_CONTENT_98765"
    doc_service_1, _, _, _, _, _ = _build_services(initialized_db_path, temp_settings)

    reg = doc_service_1.register_document(
        DocumentCreate(
            title="SYNTHETIC Audit Test",
            filename="audit.txt",
            file_format=".txt",
            owner="Security Team",
            department="Security",
            version="1.0",
            access_scope=AccessScope.PUBLIC_INTERNAL,
            mime_type="text/plain",
            is_sample=True,
        ),
        file_bytes=secret_marker.encode("utf-8"),
        actor="tester_a",
    )
    assert reg.success is True and reg.record is not None
    doc_service_1.approve_document(reg.record.id, reviewer="reviewer_b", notes="Looks good")

    # Simulate restart with fresh service & repo instances
    doc_service_2, _, _, _, _, _ = _build_services(initialized_db_path, temp_settings)
    reloaded = doc_service_2.get_document(reg.record.id)
    assert reloaded is not None
    assert reloaded.approval_status == ApprovalStatus.APPROVED.value
    assert reloaded.decision_by == "reviewer_b"
    assert reloaded.decision_at is not None

    conn = get_connection(initialized_db_path)
    try:
        fk_enabled = conn.execute("PRAGMA foreign_keys;").fetchone()[0]
        assert fk_enabled == 1

        audit_rows = conn.execute("SELECT * FROM governance_audit_log").fetchall()
        assert len(audit_rows) >= 2
        for row in audit_rows:
            assert secret_marker not in str(dict(row))
    finally:
        conn.close()


def test_verification_reports_pending_when_empty(
    initialized_db_path: Path,
    temp_settings: AppSettings,
) -> None:
    _, _, _, verifier, _, _ = _build_services(initialized_db_path, temp_settings)
    checks = verifier.run_checks()
    overall = next(c for c in checks if c.name == "Overall Week 01 Readiness")
    assert overall.status_label == "PENDING"
    assert overall.passed is False
