"""Structured Pydantic data models for the representative question set."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class QuestionCategory(str, Enum):
    """Categories for Week 01 representative evaluation questions."""

    # Stage 2 primary categories
    SINGLE_DOCUMENT = "single_document"
    MULTI_DOCUMENT = "multi_document"
    POLICY_QUESTION = "policy_question"
    AMBIGUOUS = "ambiguous"
    NO_SUPPORTING_EVIDENCE = "no_supporting_evidence"
    RESTRICTED_ACCESS_ATTEMPT = "restricted_access_attempt"

    # Stage 1 backward-compatible categories
    POLICY_LOOKUP = "policy_lookup"
    PROCEDURE_STEPS = "procedure_steps"
    COMPLIANCE_BOUNDARY = "compliance_boundary"
    COMPARISON = "comparison"
    SUMMARIZATION = "summarization"
    OUT_OF_SCOPE_EXCLUSION = "out_of_scope_exclusion"


class QuestionPriority(str, Enum):
    """Priority levels for representative questions."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class QuestionStatus(str, Enum):
    """Verification status of a representative question."""

    ANSWERABLE = "answerable"
    UNVERIFIED = "unverified"
    UNANSWERABLE = "unanswerable"


def _utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class QuestionBase(BaseModel):
    """Shared fields for a representative evaluation question."""

    model_config = ConfigDict(str_strip_whitespace=True, use_enum_values=True)

    question_text: str = Field(..., min_length=5, max_length=1000)
    category: QuestionCategory = Field(default=QuestionCategory.SINGLE_DOCUMENT)
    priority: QuestionPriority = Field(default=QuestionPriority.MEDIUM)
    expected_access_scope: str = Field(default="department_only", min_length=2, max_length=60)
    target_document_ref: Optional[str] = Field(default=None, max_length=255)
    target_document_id: Optional[int] = Field(default=None, gt=0)
    expected_answer_notes: Optional[str] = Field(default=None, max_length=1500)
    status: QuestionStatus = Field(default=QuestionStatus.UNVERIFIED)
    expects_refusal: bool = Field(default=False)
    is_sample: bool = Field(default=False)
    notes: Optional[str] = Field(default=None, max_length=1000)


class QuestionCreate(QuestionBase):
    """Payload used to register a new representative question."""


class QuestionUpdate(BaseModel):
    """Editable fields for an existing representative question."""

    model_config = ConfigDict(str_strip_whitespace=True, use_enum_values=True)

    question_text: Optional[str] = Field(default=None, min_length=5, max_length=1000)
    category: Optional[QuestionCategory] = Field(default=None)
    priority: Optional[QuestionPriority] = Field(default=None)
    expected_access_scope: Optional[str] = Field(default=None, min_length=2, max_length=60)
    target_document_ref: Optional[str] = Field(default=None, max_length=255)
    target_document_id: Optional[int] = Field(default=None, gt=0)
    expected_answer_notes: Optional[str] = Field(default=None, max_length=1500)
    status: Optional[QuestionStatus] = Field(default=None)
    expects_refusal: Optional[bool] = Field(default=None)
    notes: Optional[str] = Field(default=None, max_length=1000)


class QuestionRecord(QuestionBase):
    """Persisted representative question returned from SQLite."""

    id: int = Field(..., gt=0)
    question_uid: Optional[str] = Field(default=None)
    created_at: str = Field(default_factory=_utc_now_iso)
    updated_at: str = Field(default_factory=_utc_now_iso)
