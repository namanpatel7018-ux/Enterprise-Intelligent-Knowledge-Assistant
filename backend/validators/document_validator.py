"""Metadata and safety validation rules for enterprise document registration."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional

from backend.models.document import DocumentCreate
from backend.services.format_validator import FormatValidator
from config.settings import AppSettings, get_settings


@dataclass(frozen=True)
class ValidationResult:
    """Structured result returned by validation operations."""

    is_valid: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    should_exclude: bool = False
    exclusion_reason: Optional[str] = None


def validate_document_metadata(
    document: DocumentCreate,
    settings: Optional[AppSettings] = None,
) -> ValidationResult:
    """Validate document metadata against Week 01 governance policies.

    Does not auto-approve any document. Flags unauthorized scopes,
    unknown owners, and unsupported or blocked formats for exclusion/review.
    """
    cfg = settings or get_settings()
    format_validator = FormatValidator(cfg)
    errors: List[str] = []
    warnings: List[str] = []
    should_exclude = False
    exclusion_reason: Optional[str] = None

    # Format + MIME + size policy checks
    fmt_result = format_validator.validate_file(
        filename=f"file{document.file_format}",
        mime_type=document.mime_type,
        size_bytes=document.file_size_bytes,
    )
    errors.extend(fmt_result.errors)
    if fmt_result.policy in {"blocked", "unsupported", "missing"}:
        should_exclude = True
        exclusion_reason = f"{fmt_result.policy.title()} file format: {document.file_format}"

    # Owner completeness check (warn so unknown owners stay pending or get rejected)
    owner_lower = document.owner.strip().lower()
    if owner_lower in cfg.unknown_owner_values:
        warnings.append(
            f"Owner '{document.owner}' is marked unknown/placeholder. "
            "Confirm a responsible owner before approval."
        )

    # Access scope boundary check
    scope_val = (
        document.access_scope.value
        if hasattr(document.access_scope, "value")
        else str(document.access_scope)
    )
    if scope_val in cfg.excluded_access_scopes:
        should_exclude = True
        scope_reason = f"Access scope '{scope_val}' is unauthorized."
        exclusion_reason = (
            f"{exclusion_reason}; {scope_reason}" if exclusion_reason else scope_reason
        )
        warnings.append(
            "Document is classified as UNAUTHORIZED and will be rejected and excluded."
        )

    # Filename extension consistency check
    if not document.filename.lower().endswith(document.file_format.lower()):
        warnings.append(
            f"Filename '{document.filename}' does not end with declared format '{document.file_format}'."
        )

    is_valid = len(errors) == 0
    return ValidationResult(
        is_valid=is_valid,
        errors=errors,
        warnings=warnings,
        should_exclude=should_exclude,
        exclusion_reason=exclusion_reason,
    )
