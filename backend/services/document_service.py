"""Business service for managing the Week 01 document inventory and lifecycle."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Dict, List, Optional

from backend.models.document import (
    ApprovalStatus,
    DocumentCreate,
    DocumentRecord,
    DocumentUpdate,
)
from backend.repositories.document_repository import DocumentRepository
from backend.services.access_control_service import AccessControlService
from backend.services.file_storage_service import FileStorageService
from backend.services.format_validator import FormatValidator
from backend.validators.document_validator import ValidationResult, validate_document_metadata
from config.settings import AppSettings, get_settings


def _enum_value(value: object) -> str:
    return value.value if isinstance(value, Enum) else str(value)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@dataclass(frozen=True)
class DocumentRegistrationResult:
    """Outcome of attempting to register a document metadata record."""

    success: bool
    record: Optional[DocumentRecord]
    validation: ValidationResult


class DocumentService:
    """Coordinates validation, safe file storage, exclusion rules, and lifecycle."""

    def __init__(
        self,
        repository: Optional[DocumentRepository] = None,
        format_validator: Optional[FormatValidator] = None,
        access_control: Optional[AccessControlService] = None,
        file_storage: Optional[FileStorageService] = None,
        settings: Optional[AppSettings] = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._repository = repository or DocumentRepository()
        self._format_validator = format_validator or FormatValidator(self._settings)
        self._access_control = access_control or AccessControlService(self._settings)
        self._file_storage = file_storage or FileStorageService(self._settings)

    def register_document(
        self,
        payload: DocumentCreate,
        file_bytes: Optional[bytes] = None,
        allow_duplicate: bool = False,
        actor: str = "local_user",
    ) -> DocumentRegistrationResult:
        """Validate and persist document metadata (and optional raw uploaded file).

        Rules:
        - Uploaded documents always start as `pending_review` (never auto-approved).
        - `unauthorized` scope documents are automatically excluded/rejected and
          stored in `data/rejected/` (never `data/approved/`).
        - Blocked/unsupported formats, invalid MIME types, oversized files, and
          duplicates are rejected before saving to `uploads/`.
        """
        # If raw file bytes are supplied, compute exact size before validation.
        if file_bytes is not None:
            payload = payload.model_copy(update={"file_size_bytes": len(file_bytes)})

        validation = validate_document_metadata(payload, self._settings)

        # Lightweight content-signature / structural check when raw bytes are uploaded.
        if file_bytes is not None and self._format_validator.is_supported(payload.file_format):
            sig_errors = self._format_validator.validate_content_signature(
                payload.file_format, file_bytes
            )
            if sig_errors:
                validation = ValidationResult(
                    is_valid=False,
                    errors=[*validation.errors, *sig_errors],
                    warnings=validation.warnings,
                    should_exclude=True,
                    exclusion_reason="Content signature validation failed.",
                )

        # Duplicate check (title/filename + version)
        if not allow_duplicate:
            dup = self._repository.find_duplicate(
                title=payload.title,
                filename=payload.filename,
                version=payload.version,
            )
            if dup is not None:
                dup_validation = ValidationResult(
                    is_valid=False,
                    errors=[
                        f"Duplicate registration detected: matches {dup.document_uid} "
                        f"('{dup.title}', v{dup.version})."
                    ],
                    warnings=validation.warnings,
                    should_exclude=validation.should_exclude,
                    exclusion_reason=validation.exclusion_reason,
                )
                return DocumentRegistrationResult(
                    success=False,
                    record=None,
                    validation=dup_validation,
                )

        # Hard errors (blocked/unsupported format, bad MIME, oversized) reject registration.
        if not validation.is_valid:
            return DocumentRegistrationResult(
                success=False,
                record=None,
                validation=validation,
            )

        is_unauthorized = validation.should_exclude or self._access_control.is_scope_excluded(
            _enum_value(payload.access_scope)
        )
        if is_unauthorized:
            initial_status = ApprovalStatus.EXCLUDED.value
            exclusion_reason = (
                validation.exclusion_reason or "Excluded by access boundary policy."
            )
            target_zone = "rejected"
            decision_by = "policy_engine"
            decision_notes = exclusion_reason
            decision_at = _utc_now_iso()
        else:
            initial_status = ApprovalStatus.PENDING_REVIEW.value
            exclusion_reason = None
            target_zone = "uploads"
            decision_by = None
            decision_notes = None
            decision_at = None

        stored_filename: Optional[str] = None
        stored_path: Optional[str] = None
        is_metadata_only = file_bytes is None

        if file_bytes is not None:
            saved = self._file_storage.save_bytes(
                original_filename=payload.filename,
                content=file_bytes,
                zone=target_zone,
            )
            stored_filename = saved.stored_filename
            stored_path = str(saved.stored_path)

        record = self._repository.add(
            payload,
            approval_status=initial_status,
            exclusion_reason=exclusion_reason,
            stored_filename=stored_filename,
            stored_path=stored_path,
            is_metadata_only=is_metadata_only,
            decision_by=decision_by,
            decision_notes=decision_notes,
            decision_at=decision_at,
        )
        self._repository.record_audit_event(
            entity_type="document",
            entity_id=record.id,
            action="registered_excluded" if is_unauthorized else "registered_pending",
            actor=actor,
            notes=exclusion_reason or "Initial Week 01 registration.",
        )
        return DocumentRegistrationResult(
            success=True,
            record=record,
            validation=validation,
        )

    def list_documents(self, include_sample: bool = True) -> List[DocumentRecord]:
        """Return registered documents."""
        return self._repository.list_all(include_sample=include_sample)

    def list_approved_collection(self, include_sample: bool = True) -> List[DocumentRecord]:
        """Return only approved, non-unauthorized documents available for future stages."""
        return self._repository.search_and_filter(
            include_sample=include_sample,
            approved_only=True,
        )

    def search_documents(
        self,
        query: Optional[str] = None,
        file_format: Optional[str] = None,
        owner: Optional[str] = None,
        access_scope: Optional[str] = None,
        approval_status: Optional[str] = None,
        include_sample: bool = True,
    ) -> List[DocumentRecord]:
        """Search and filter the document inventory."""
        return self._repository.search_and_filter(
            query=query,
            file_format=file_format,
            owner=owner,
            access_scope=access_scope,
            approval_status=approval_status,
            include_sample=include_sample,
        )

    def get_document(self, doc_id: int) -> Optional[DocumentRecord]:
        """Fetch a single document record by ID."""
        return self._repository.get_by_id(doc_id)

    def edit_document_metadata(
        self,
        doc_id: int,
        payload: DocumentUpdate,
        actor: str = "local_reviewer",
    ) -> Optional[DocumentRecord]:
        """Update permitted metadata fields and re-enforce unauthorized exclusion."""
        existing = self._repository.get_by_id(doc_id)
        if existing is None:
            return None

        updated = self._repository.update_metadata(doc_id, payload)
        if updated is None:
            return None

        # If edited into UNAUTHORIZED scope, immediately exclude/reject it.
        if self._access_control.is_scope_excluded(_enum_value(updated.access_scope)):
            updated = self.update_document_status(
                doc_id=doc_id,
                new_status=ApprovalStatus.REJECTED,
                reason="Access scope changed to unauthorized; automatically rejected.",
                reviewer=actor,
            )
        else:
            self._repository.record_audit_event(
                entity_type="document",
                entity_id=doc_id,
                action="metadata_updated",
                actor=actor,
                notes="Updated permitted document metadata.",
            )
        return updated

    def approve_document(
        self,
        doc_id: int,
        reviewer: str,
        notes: Optional[str] = None,
    ) -> Optional[DocumentRecord]:
        """Explicitly approve a pending document and move its file to `approved/`."""
        if not reviewer or not reviewer.strip():
            raise ValueError("Reviewer name is required for approval decisions.")
        return self.update_document_status(
            doc_id=doc_id,
            new_status=ApprovalStatus.APPROVED,
            reason=notes,
            reviewer=reviewer.strip(),
        )

    def reject_document(
        self,
        doc_id: int,
        reviewer: str,
        reason: str,
    ) -> Optional[DocumentRecord]:
        """Explicitly reject a document and move its file to `rejected/`."""
        if not reviewer or not reviewer.strip():
            raise ValueError("Reviewer name is required for rejection decisions.")
        if not reason or not reason.strip():
            raise ValueError("A rejection reason is required.")
        return self.update_document_status(
            doc_id=doc_id,
            new_status=ApprovalStatus.REJECTED,
            reason=reason.strip(),
            reviewer=reviewer.strip(),
        )

    def get_summary_metrics(self) -> Dict[str, int]:
        """Return live aggregate counts from SQLite for dashboard metrics."""
        status_counts = self._repository.count_by_status()
        scope_counts = self._repository.count_by_scope()
        total = sum(status_counts.values())
        return {
            "total": total,
            "approved": status_counts.get(ApprovalStatus.APPROVED.value, 0),
            "pending_review": status_counts.get(ApprovalStatus.PENDING_REVIEW.value, 0),
            "excluded": status_counts.get(ApprovalStatus.EXCLUDED.value, 0),
            "rejected": status_counts.get(ApprovalStatus.REJECTED.value, 0),
            "unauthorized": scope_counts.get("unauthorized", 0),
        }

    def get_scope_distribution(self) -> Dict[str, int]:
        """Return document counts grouped by access scope."""
        return self._repository.count_by_scope()

    def update_document_status(
        self,
        doc_id: int,
        new_status: ApprovalStatus,
        reason: Optional[str] = None,
        reviewer: str = "local_reviewer",
    ) -> Optional[DocumentRecord]:
        """Explicitly transition a document's review status with backend enforcement."""
        existing = self._repository.get_by_id(doc_id)
        if existing is None:
            return None

        target_status = _enum_value(new_status)

        # Prevent approving unauthorized, unsupported, or unknown-owner documents.
        if target_status == ApprovalStatus.APPROVED.value:
            if self._access_control.is_scope_excluded(_enum_value(existing.access_scope)):
                raise ValueError(
                    "Cannot approve a document with an unauthorized access scope."
                )
            if not self._format_validator.is_supported(existing.file_format):
                raise ValueError(
                    f"Cannot approve a document with unsupported format '{existing.file_format}'."
                )
            if existing.owner.strip().lower() in self._settings.unknown_owner_values:
                raise ValueError(
                    f"Cannot approve a document with unknown owner '{existing.owner}'."
                )

        # Move stored file to matching zone if a file exists on disk.
        new_stored_name: Optional[str] = None
        new_stored_path: Optional[str] = None
        if existing.stored_path:
            target_zone = None
            if target_status == ApprovalStatus.APPROVED.value:
                target_zone = "approved"
            elif target_status in {
                ApprovalStatus.REJECTED.value,
                ApprovalStatus.EXCLUDED.value,
            }:
                target_zone = "rejected"

            if target_zone is not None:
                try:
                    moved = self._file_storage.move_to_zone(existing.stored_path, target_zone)
                    new_stored_name = moved.stored_filename
                    new_stored_path = str(moved.stored_path)
                except FileNotFoundError:
                    new_stored_name = existing.stored_filename
                    new_stored_path = existing.stored_path

        exclusion_reason = (
            reason
            if target_status in {ApprovalStatus.REJECTED.value, ApprovalStatus.EXCLUDED.value}
            else None
        )
        updated = self._repository.update_status(
            doc_id,
            new_status,
            exclusion_reason=exclusion_reason,
            decision_by=reviewer,
            decision_notes=reason,
            stored_filename=new_stored_name,
            stored_path=new_stored_path,
        )
        if updated is not None:
            self._repository.record_audit_event(
                entity_type="document",
                entity_id=doc_id,
                action=f"status_{target_status}",
                actor=reviewer,
                notes=reason,
            )
        return updated
