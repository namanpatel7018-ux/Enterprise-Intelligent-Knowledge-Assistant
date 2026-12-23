"""Structured Pydantic data models for enterprise documents."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class AccessScope(str, Enum):
    """Defined document access boundaries for Week 01 governance.

    Governance classification mapping:
    - PUBLIC       -> PUBLIC_INTERNAL
    - DEPARTMENT   -> DEPARTMENT_ONLY
    - RESTRICTED   -> TEAM_RESTRICTED, CONFIDENTIAL
    - UNAUTHORIZED -> UNAUTHORIZED
    """

    PUBLIC_INTERNAL = "public_internal"
    DEPARTMENT_ONLY = "department_only"
    TEAM_RESTRICTED = "team_restricted"
    CONFIDENTIAL = "confidential"
    UNAUTHORIZED = "unauthorized"


class ApprovalStatus(str, Enum):
    """Review lifecycle status. Uploaded documents never auto-approve."""

    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    EXCLUDED = "excluded"
    REJECTED = "rejected"


def _utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class DocumentBase(BaseModel):
    """Shared document metadata fields and validation rules."""

    model_config = ConfigDict(str_strip_whitespace=True, use_enum_values=True)

    title: str = Field(..., min_length=2, max_length=200)
    filename: str = Field(..., min_length=1, max_length=255)
    file_format: str = Field(..., min_length=2, max_length=16)
    owner: str = Field(..., min_length=2, max_length=120)
    department: str = Field(default="Unspecified", min_length=2, max_length=120)
    version: str = Field(..., min_length=1, max_length=40)
    access_scope: AccessScope = Field(default=AccessScope.DEPARTMENT_ONLY)
    file_size_bytes: int = Field(default=0, ge=0)
    is_sample: bool = Field(default=False)
    notes: Optional[str] = Field(default=None, max_length=1000)

    @field_validator("file_format")
    @classmethod
    def normalize_file_format(cls, value: str) -> str:
        """Normalize extension to lowercase with a single leading dot."""
        normalized = value.strip().lower()
        if not normalized.startswith("."):
            normalized = f".{normalized}"
        if len(normalized) < 2 or not normalized[1:].isalnum():
            raise ValueError(f"Invalid file format extension: '{value}'")
        return normalized

    @field_validator("filename")
    @classmethod
    def validate_filename_no_traversal(cls, value: str) -> str:
        """Reject path separators and traversal patterns in filename."""
        if "/" in value or "\\" in value or ".." in value:
            raise ValueError("Filename must not contain path separators or '..'.")
        return value


class DocumentCreate(DocumentBase):
    """Payload used to register a new document metadata record."""

    # Explicitly defaulted to pending_review so uploads are never auto-authorized.
    approval_status: ApprovalStatus = Field(default=ApprovalStatus.PENDING_REVIEW)
    authorization_note: Optional[str] = Field(default=None, max_length=500)
    original_file_location: Optional[str] = Field(default=None, max_length=500)
    mime_type: Optional[str] = Field(default=None, max_length=150)


class DocumentUpdate(BaseModel):
    """Permitted editable metadata fields for an existing document."""

    model_config = ConfigDict(str_strip_whitespace=True, use_enum_values=True)

    title: Optional[str] = Field(default=None, min_length=2, max_length=200)
    owner: Optional[str] = Field(default=None, min_length=2, max_length=120)
    department: Optional[str] = Field(default=None, min_length=2, max_length=120)
    version: Optional[str] = Field(default=None, min_length=1, max_length=40)
    access_scope: Optional[AccessScope] = Field(default=None)
    authorization_note: Optional[str] = Field(default=None, max_length=500)
    notes: Optional[str] = Field(default=None, max_length=1000)


class DocumentRecord(DocumentBase):
    """Persisted document metadata record returned from SQLite."""

    id: int = Field(..., gt=0)
    document_uid: Optional[str] = Field(default=None)
    approval_status: ApprovalStatus = Field(default=ApprovalStatus.PENDING_REVIEW)
    exclusion_reason: Optional[str] = Field(default=None, max_length=500)
    stored_filename: Optional[str] = Field(default=None, max_length=300)
    stored_path: Optional[str] = Field(default=None, max_length=600)
    original_file_location: Optional[str] = Field(default=None, max_length=500)
    mime_type: Optional[str] = Field(default=None, max_length=150)
    authorization_note: Optional[str] = Field(default=None, max_length=500)
    decision_by: Optional[str] = Field(default=None, max_length=120)
    decision_notes: Optional[str] = Field(default=None, max_length=500)
    decision_at: Optional[str] = Field(default=None)
    is_metadata_only: bool = Field(default=True)
    created_at: str = Field(default_factory=_utc_now_iso)
    updated_at: str = Field(default_factory=_utc_now_iso)
