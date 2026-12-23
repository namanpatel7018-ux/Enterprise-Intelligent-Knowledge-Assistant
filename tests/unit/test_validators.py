"""Unit tests for format validation and document metadata validator."""

from __future__ import annotations

from backend.models.document import AccessScope, DocumentCreate
from backend.services.access_control_service import AccessControlService
from backend.services.format_validator import FormatValidator
from backend.validators.document_validator import validate_document_metadata


def test_format_validator_supported_and_blocked() -> None:
    validator = FormatValidator()
    assert validator.is_supported("report.pdf") is True
    assert validator.is_supported(".docx") is True
    assert validator.is_blocked("installer.exe") is True
    assert validator.is_supported("installer.exe") is False
    assert validator.describe_policy("notes.md") == "supported"
    assert validator.describe_policy("script.ps1") == "blocked"
    assert validator.describe_policy("image.bmp") == "unsupported"


def test_validator_flags_unauthorized_scope_for_exclusion() -> None:
    doc = DocumentCreate(
        title="Sample Unauthorized",
        filename="sample.pdf",
        file_format=".pdf",
        owner="External Source",
        version="1.0",
        access_scope=AccessScope.UNAUTHORIZED,
        is_sample=True,
    )
    result = validate_document_metadata(doc)
    assert result.is_valid is True
    assert result.should_exclude is True
    assert result.exclusion_reason is not None


def test_validator_rejects_blocked_format() -> None:
    doc = DocumentCreate(
        title="Blocked Executable",
        filename="tool.exe",
        file_format=".exe",
        owner="Unknown",
        version="1.0",
        access_scope=AccessScope.DEPARTMENT_ONLY,
        is_sample=True,
    )
    result = validate_document_metadata(doc)
    assert result.is_valid is False
    assert result.should_exclude is True


def test_access_control_service_excludes_unauthorized() -> None:
    service = AccessControlService()
    assert service.is_scope_valid("public_internal") is True
    assert service.is_scope_valid("nonexistent_scope") is False
    assert service.is_scope_excluded("unauthorized") is True
    assert service.is_scope_excluded("department_only") is False
