"""Orchestration service for Week 02 structured document extraction.

Enforces authorization, format validation, path containment, and the 25 MB
standard upload limit BEFORE opening any document file. Provides a separate,
strictly contained local dataset path for registered SynthDocQA sample PDFs
that exceed the normal UI upload limit.
"""

from __future__ import annotations

import json
from enum import Enum
from pathlib import Path
from typing import Any, Dict, Optional

from backend.extractors.registry import get_extractor_for_extension
from backend.models.document import DocumentRecord
from backend.models.extraction import ExtractionResult
from backend.repositories.document_repository import DocumentRepository
from backend.services.access_control_service import AccessControlService
from backend.services.format_validator import FormatValidator
from config.settings import AppSettings, get_settings


def _enum_value(value: object) -> str:
    return value.value if isinstance(value, Enum) else str(value)


def _governance_metadata(record: DocumentRecord, access_control: AccessControlService) -> Dict[str, Any]:
    """Extract Week 01 governance metadata without overwriting embedded file metadata."""
    scope_val = _enum_value(record.access_scope)
    return {
        "document_uid": record.document_uid,
        "title": record.title,
        "owner": record.owner,
        "department": record.department,
        "version": record.version,
        "access_scope": scope_val,
        "access_classification": access_control.classify_scope(scope_val),
        "approval_status": _enum_value(record.approval_status),
        "is_sample": record.is_sample,
        "is_metadata_only": record.is_metadata_only,
        "authorization_note": record.authorization_note,
        "original_file_location": record.original_file_location,
        "notes": record.notes,
    }


class ExtractionService:
    """Safely extracts structured content from permitted documents."""

    def __init__(
        self,
        settings: Optional[AppSettings] = None,
        document_repository: Optional[DocumentRepository] = None,
        format_validator: Optional[FormatValidator] = None,
        access_control: Optional[AccessControlService] = None,
        approved_datasets_dir: Optional[Path] = None,
        extracted_output_dir: Optional[Path] = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._document_repository = document_repository or DocumentRepository(
            self._settings.database_path
        )
        self._format_validator = format_validator or FormatValidator(self._settings)
        self._access_control = access_control or AccessControlService(self._settings)
        self._approved_datasets_dir = (
            Path(approved_datasets_dir)
            if approved_datasets_dir is not None
            else (self._settings.data_dir / "datasets" / "synthdocqa" / "pdfs")
        )
        self._extracted_output_dir = (
            Path(extracted_output_dir)
            if extracted_output_dir is not None
            else (self._settings.data_dir / "extracted")
        )

    @staticmethod
    def _ensure_contained(target_path: Path, allowed_roots: list[Path]) -> Path:
        """Resolve path and verify it resides strictly within an allowed root directory."""
        resolved = target_path.resolve()
        for root in allowed_roots:
            root_resolved = root.resolve()
            if root_resolved in resolved.parents:
                return resolved
        raise PermissionError(
            f"Path traversal or unmanaged location blocked for '{target_path.name}'."
        )

    def _reject_unauthorized_record(self, record: DocumentRecord) -> None:
        """Raise PermissionError when a document record is unauthorized, rejected, or excluded."""
        scope_val = _enum_value(record.access_scope)
        status_val = _enum_value(record.approval_status)
        if self._access_control.is_scope_excluded(scope_val):
            raise PermissionError(
                f"Document '{record.document_uid or record.id}' is UNAUTHORIZED and cannot be extracted."
            )
        if status_val in {"rejected", "excluded"}:
            raise PermissionError(
                f"Document '{record.document_uid or record.id}' has status '{status_val}' "
                "and cannot be extracted."
            )

    def extract_file(
        self,
        file_path: Path,
        enforce_size_limit: bool = True,
        allowed_roots: Optional[list[Path]] = None,
    ) -> ExtractionResult:
        """Validate path, format, size, and signature, then run the matching extractor."""
        roots = allowed_roots or [
            self._settings.uploads_dir,
            self._settings.approved_dir,
            self._settings.sample_dir,
        ]
        resolved = self._ensure_contained(Path(file_path), roots)

        if not resolved.exists():
            return ExtractionResult(
                source_filename=resolved.name,
                source_format=resolved.suffix.lower(),
                source_path=str(resolved),
                extractor_name="extraction_service",
                status="failed",
                error_message=f"File not found: '{resolved.name}'.",
            )

        ext = resolved.suffix.lower()
        if not self._format_validator.is_supported(ext):
            raise ValueError(
                f"Unsupported or blocked file format '{ext}' for '{resolved.name}'."
            )

        size_bytes = resolved.stat().st_size
        if enforce_size_limit and size_bytes > self._settings.max_file_size_bytes:
            limit_mb = self._settings.max_file_size_bytes / (1024 * 1024)
            raise ValueError(
                f"File '{resolved.name}' ({size_bytes} bytes) exceeds standard {limit_mb:.0f} MB limit."
            )

        extractor = get_extractor_for_extension(ext)
        return extractor.extract(resolved)

    def extract_registered_document(
        self,
        doc_id: int,
        requested_department: Optional[str] = None,
        is_explicitly_authorized: bool = False,
    ) -> ExtractionResult:
        """Extract a managed, approved document after backend access-control enforcement."""
        record = self._document_repository.get_by_id(doc_id)
        if record is None:
            raise ValueError(f"Document ID {doc_id} not found.")

        self._reject_unauthorized_record(record)
        decision = self._access_control.check_document_access(
            record,
            requested_department=requested_department,
            is_explicitly_authorized=is_explicitly_authorized,
        )
        if not decision.allowed:
            raise PermissionError(decision.reason)

        if not record.stored_path:
            raise ValueError(
                f"Document '{record.document_uid or record.id}' is metadata-only and has no stored file."
            )

        result = self.extract_file(
            Path(record.stored_path),
            enforce_size_limit=True,
            allowed_roots=[self._settings.approved_dir, self._settings.sample_dir],
        )
        return result.model_copy(
            update={
                "document_uid": record.document_uid,
                "access_scope": _enum_value(record.access_scope),
                "is_sample": record.is_sample,
                "governance_metadata": _governance_metadata(record, self._access_control),
            }
        )

    def extract_registered_sample(self, doc_id: int) -> ExtractionResult:
        """Restricted local path for registered SynthDocQA sample PDFs exceeding 25 MB.

        Enforces:
        - Record must exist, be `is_sample=True`, and not be unauthorized/rejected/excluded.
        - Does NOT modify the 25 MB normal upload limit and does NOT auto-approve the sample.
        - Strict resolved-path containment inside `data/datasets/synthdocqa/pdfs/`.
        - Validates PDF header signature (`%PDF-`) before opening with PyMuPDF.
        """
        record = self._document_repository.get_by_id(doc_id)
        if record is None:
            raise ValueError(f"Document ID {doc_id} not found.")

        self._reject_unauthorized_record(record)
        if not record.is_sample:
            raise PermissionError(
                "Local dataset extraction path is restricted to registered sample documents only."
            )
        if not record.original_file_location:
            raise ValueError(
                f"Sample document '{record.document_uid or record.id}' has no original_file_location."
            )
        if record.file_format.lower() != ".pdf":
            raise ValueError(
                f"Local dataset extraction path currently supports PDF samples only (got '{record.file_format}')."
            )

        resolved = self._ensure_contained(
            Path(record.original_file_location),
            [self._approved_datasets_dir],
        )
        if not resolved.exists():
            raise FileNotFoundError(f"Sample PDF not found: '{resolved.name}'.")
        if resolved.name != record.filename:
            raise ValueError(
                f"Filename mismatch: registered '{record.filename}', resolved '{resolved.name}'."
            )

        with resolved.open("rb") as fh:
            if fh.read(5) != b"%PDF-":
                raise ValueError(
                    f"Sample file '{resolved.name}' failed PDF header signature validation."
                )

        extractor = get_extractor_for_extension(".pdf")
        result = extractor.extract(resolved)
        return result.model_copy(
            update={
                "document_uid": record.document_uid,
                "access_scope": _enum_value(record.access_scope),
                "is_sample": True,
                "governance_metadata": _governance_metadata(record, self._access_control),
            }
        )

    def save_extraction_artifact(self, result: ExtractionResult, filename_stem: Optional[str] = None) -> Path:
        """Persist extraction output as JSON inside the Git-ignored `data/extracted/` directory."""
        self._extracted_output_dir.mkdir(parents=True, exist_ok=True)
        stem = filename_stem or result.document_uid or Path(result.source_filename).stem
        safe_stem = "".join(ch if ch.isalnum() or ch in {"_", "-"} else "_" for ch in stem)
        out_path = (self._extracted_output_dir / f"{safe_stem}.extracted.json").resolve()
        if self._extracted_output_dir.resolve() not in out_path.parents:
            raise PermissionError("Refusing to write extraction artifact outside data/extracted/.")
        out_path.write_text(
            json.dumps(result.model_dump(mode="json"), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        return out_path
