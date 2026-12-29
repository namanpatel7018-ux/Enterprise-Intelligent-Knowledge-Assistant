"""Integration tests for ExtractionService authorization, containment, and sample path."""

from __future__ import annotations

from pathlib import Path

import pymupdf
import pytest

from backend.models.document import AccessScope, DocumentCreate
from backend.repositories.document_repository import DocumentRepository
from backend.services.access_control_service import AccessControlService
from backend.services.document_service import DocumentService
from backend.services.extraction_service import ExtractionService
from backend.services.file_storage_service import FileStorageService
from backend.services.format_validator import FormatValidator
from config.settings import AppSettings


def _make_pdf_bytes(text: str) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), text, fontsize=12)
    data = doc.tobytes()
    doc.close()
    return data


def _build_services(db_path: Path, settings: AppSettings, datasets_dir: Path):
    doc_repo = DocumentRepository(db_path)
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
    extraction_service = ExtractionService(
        settings=settings,
        document_repository=doc_repo,
        format_validator=fmt,
        access_control=access,
        approved_datasets_dir=datasets_dir,
        extracted_output_dir=settings.data_dir / "extracted",
    )
    return doc_service, extraction_service


def test_extraction_service_enforces_auth_and_preserves_metadata(
    initialized_db_path: Path,
    temp_settings: AppSettings,
) -> None:
    datasets_dir = temp_settings.data_dir / "datasets" / "synthdocqa" / "pdfs"
    datasets_dir.mkdir(parents=True, exist_ok=True)
    doc_service, ext_service = _build_services(initialized_db_path, temp_settings, datasets_dir)

    # Unauthorized doc must be rejected before opening file
    unauth = doc_service.register_document(
        DocumentCreate(
            title="Unauth Doc",
            filename="unauth.txt",
            file_format=".txt",
            owner="External",
            version="1.0",
            access_scope=AccessScope.UNAUTHORIZED,
            mime_type="text/plain",
            is_sample=True,
        ),
        file_bytes=b"secret body",
    ).record
    assert unauth is not None
    with pytest.raises(PermissionError, match="UNAUTHORIZED"):
        ext_service.extract_registered_document(unauth.id)

    # Department doc requires approval AND matching department
    dept = doc_service.register_document(
        DocumentCreate(
            title="HR Policy",
            filename="hr.txt",
            file_format=".txt",
            owner="HR Lead",
            department="HR",
            version="2.0",
            access_scope=AccessScope.DEPARTMENT_ONLY,
            mime_type="text/plain",
            is_sample=True,
        ),
        file_bytes=b"HR leave policy text.",
    ).record
    assert dept is not None
    with pytest.raises(PermissionError, match="pending_review"):
        ext_service.extract_registered_document(dept.id, requested_department="HR")

    doc_service.approve_document(dept.id, reviewer="Admin")
    with pytest.raises(PermissionError, match="HR"):
        ext_service.extract_registered_document(dept.id, requested_department="IT")

    res = ext_service.extract_registered_document(dept.id, requested_department="HR")
    assert res.status == "success"
    assert "HR leave policy text." in res.full_text
    assert res.governance_metadata["owner"] == "HR Lead"
    assert res.governance_metadata["access_scope"] == "department_only"
    assert res.embedded_metadata["encoding"] == "utf-8"

    # Save extracted artifact inside data/extracted/
    artifact = ext_service.save_extraction_artifact(res)
    assert artifact.exists()
    assert (temp_settings.data_dir / "extracted").resolve() in artifact.resolve().parents


def test_extraction_service_blocks_path_traversal(
    initialized_db_path: Path,
    temp_settings: AppSettings,
) -> None:
    datasets_dir = temp_settings.data_dir / "datasets" / "synthdocqa" / "pdfs"
    datasets_dir.mkdir(parents=True, exist_ok=True)
    _, ext_service = _build_services(initialized_db_path, temp_settings, datasets_dir)

    outside = temp_settings.base_dir / "outside.txt"
    outside.write_text("outside content", encoding="utf-8")
    with pytest.raises(PermissionError, match="Path traversal"):
        ext_service.extract_file(outside)


def test_restricted_sample_extraction_path_and_non_auto_approval(
    initialized_db_path: Path,
    temp_settings: AppSettings,
) -> None:
    datasets_dir = temp_settings.data_dir / "datasets" / "synthdocqa" / "pdfs"
    datasets_dir.mkdir(parents=True, exist_ok=True)
    sample_pdf = datasets_dir / "synthetic_sample.pdf"
    sample_pdf.write_bytes(_make_pdf_bytes("Synthetic SynthDocQA sample page text."))

    doc_service, ext_service = _build_services(initialized_db_path, temp_settings, datasets_dir)

    sample_rec = doc_service.register_document(
        DocumentCreate(
            title="SynthDocQA Test Sample",
            filename="synthetic_sample.pdf",
            file_format=".pdf",
            owner="Microsoft SynthDocQA",
            department="External Research Dataset",
            version="rev1",
            access_scope=AccessScope.PUBLIC_INTERNAL,
            original_file_location=str(sample_pdf),
            mime_type="application/pdf",
            is_sample=True,
        ),
        file_bytes=None,
    ).record
    assert sample_rec is not None

    res = ext_service.extract_registered_sample(sample_rec.id)
    assert res.status == "success"
    assert res.page_count == 1
    assert "Synthetic SynthDocQA sample page text." in res.full_text
    assert res.governance_metadata["approval_status"] == "pending_review"

    # Must NEVER auto-approve the sample
    reloaded = doc_service.get_document(sample_rec.id)
    assert reloaded is not None
    assert reloaded.approval_status == "pending_review"

    # Non-sample document must be rejected on the sample dataset path
    non_sample = doc_service.register_document(
        DocumentCreate(
            title="Non-Sample Record",
            filename="non_sample.pdf",
            file_format=".pdf",
            owner="Team",
            version="1.0",
            access_scope=AccessScope.PUBLIC_INTERNAL,
            original_file_location=str(sample_pdf),
            is_sample=False,
        ),
        file_bytes=None,
    ).record
    assert non_sample is not None
    with pytest.raises(PermissionError, match="restricted to registered sample"):
        ext_service.extract_registered_sample(non_sample.id)
