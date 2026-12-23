"""Unit tests for Pydantic document and question models."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from backend.models.document import AccessScope, ApprovalStatus, DocumentCreate
from backend.models.question import QuestionCategory, QuestionCreate, QuestionPriority


def test_document_create_normalizes_format_and_defaults_pending() -> None:
    doc = DocumentCreate(
        title="Sample Policy",
        filename="sample_policy.pdf",
        file_format="PDF",
        owner="Governance Team",
        version="1.0",
        access_scope=AccessScope.PUBLIC_INTERNAL,
        is_sample=True,
    )
    assert doc.file_format == ".pdf"
    assert doc.approval_status == ApprovalStatus.PENDING_REVIEW.value
    assert doc.is_sample is True


def test_document_create_rejects_path_traversal_filename() -> None:
    with pytest.raises(ValidationError):
        DocumentCreate(
            title="Invalid Path",
            filename="../secret.pdf",
            file_format=".pdf",
            owner="Test Owner",
            version="1.0",
        )


def test_question_create_validates_defaults() -> None:
    question = QuestionCreate(
        question_text="What is the approved document format policy?",
        category=QuestionCategory.POLICY_LOOKUP,
        priority=QuestionPriority.HIGH,
        is_sample=True,
    )
    assert question.expected_access_scope == "department_only"
    assert question.expects_refusal is False
