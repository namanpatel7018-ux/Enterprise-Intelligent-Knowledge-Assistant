"""Verification service producing read-only Week 01 governance readiness checks."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import List, Optional

from backend.database.connection import get_connection
from backend.services.access_control_service import AccessControlService
from backend.services.document_service import DocumentService
from backend.services.format_validator import FormatValidator
from backend.services.question_service import QuestionService
from config.settings import AppSettings, get_settings


def _enum_value(value: object) -> str:
    return value.value if isinstance(value, Enum) else str(value)


@dataclass(frozen=True)
class VerificationCheck:
    """Single verification check result displayed in the Verification Report view."""

    name: str
    passed: bool
    status_label: str  # PASS | FAIL | WARNING | PENDING
    details: str


class VerificationService:
    """Runs non-destructive governance and readiness checks for Week 01.

    Uses PASS, FAIL, WARNING, and PENDING honestly; never reports PASS when
    required evidence/data is missing.
    """

    def __init__(
        self,
        settings: Optional[AppSettings] = None,
        document_service: Optional[DocumentService] = None,
        question_service: Optional[QuestionService] = None,
        access_control: Optional[AccessControlService] = None,
        format_validator: Optional[FormatValidator] = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._document_service = document_service or DocumentService()
        self._question_service = question_service or QuestionService()
        self._access_control = access_control or AccessControlService(self._settings)
        self._format_validator = format_validator or FormatValidator(self._settings)

    def run_checks(self) -> List[VerificationCheck]:
        """Execute all Week 01 governance verification checks."""
        checks: List[VerificationCheck] = []
        docs = self._document_service.list_documents(include_sample=True)
        doc_summary = self._document_service.get_summary_metrics()
        q_summary = self._question_service.get_summary_metrics()
        q_total = int(q_summary["total"])

        # 1. Local Storage Directories
        required_dirs = [
            self._settings.database_dir,
            self._settings.uploads_dir,
            self._settings.approved_dir,
            self._settings.rejected_dir,
            self._settings.sample_dir,
        ]
        missing_dirs = [d.name for d in required_dirs if not d.exists()]
        checks.append(
            VerificationCheck(
                name="Local Storage Directories",
                passed=len(missing_dirs) == 0,
                status_label="PASS" if not missing_dirs else "FAIL",
                details=(
                    "All required local storage folders exist and are separated."
                    if not missing_dirs
                    else f"Missing folders: {', '.join(missing_dirs)}"
                ),
            )
        )

        # 2. SQLite Database Schema
        try:
            conn = get_connection(self._settings.database_path)
            try:
                tables = {
                    row["name"]
                    for row in conn.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    ).fetchall()
                }
            finally:
                conn.close()
            expected_tables = {
                "documents",
                "questions",
                "governance_audit_log",
                "schema_metadata",
            }
            missing_tables = sorted(expected_tables - tables)
            checks.append(
                VerificationCheck(
                    name="SQLite Database Schema",
                    passed=len(missing_tables) == 0,
                    status_label="PASS" if not missing_tables else "FAIL",
                    details=(
                        f"Tables verified: {', '.join(sorted(expected_tables))}."
                        if not missing_tables
                        else f"Missing tables: {', '.join(missing_tables)}"
                    ),
                )
            )
        except Exception as exc:  # pragma: no cover - defensive runtime check
            checks.append(
                VerificationCheck(
                    name="SQLite Database Schema",
                    passed=False,
                    status_label="FAIL",
                    details=f"Database error: {type(exc).__name__}",
                )
            )

        # 3. Inventory Completeness
        if doc_summary["total"] == 0:
            checks.append(
                VerificationCheck(
                    name="Inventory Completeness",
                    passed=False,
                    status_label="PENDING",
                    details="No enterprise documents have been registered yet.",
                )
            )
        elif doc_summary["approved"] == 0:
            checks.append(
                VerificationCheck(
                    name="Inventory Completeness",
                    passed=False,
                    status_label="WARNING",
                    details=(
                        f"{doc_summary['total']} document(s) registered, "
                        f"but 0 are approved yet ({doc_summary['pending_review']} pending)."
                    ),
                )
            )
        else:
            checks.append(
                VerificationCheck(
                    name="Inventory Completeness",
                    passed=True,
                    status_label="PASS",
                    details=(
                        f"{doc_summary['total']} registered "
                        f"({doc_summary['approved']} approved, "
                        f"{doc_summary['pending_review']} pending, "
                        f"{doc_summary['rejected'] + doc_summary['excluded']} rejected/excluded)."
                    ),
                )
            )

        # 4. Supported Format Policy
        checks.append(
            VerificationCheck(
                name="Supported Format Policy",
                passed=len(self._settings.supported_formats) > 0,
                status_label="PASS" if self._settings.supported_formats else "FAIL",
                details=(
                    f"{len(self._settings.supported_formats)} allowed formats: "
                    f"{', '.join(self._settings.supported_formats)}. "
                    "Note: acceptance does not imply text extraction is implemented."
                ),
            )
        )

        # 5. Invalid Format Detection
        invalid_fmt_docs = [
            d.document_uid or f"ID:{d.id}"
            for d in docs
            if not self._format_validator.is_supported(d.file_format)
        ]
        checks.append(
            VerificationCheck(
                name="Invalid Format Detection",
                passed=len(invalid_fmt_docs) == 0,
                status_label="PASS" if not invalid_fmt_docs else "FAIL",
                details=(
                    "All registered records use supported document formats."
                    if not invalid_fmt_docs
                    else f"Unsupported/blocked format detected on: {', '.join(invalid_fmt_docs)}"
                ),
            )
        )

        # 6. Missing Metadata Detection (unknown owner or undefined scope)
        missing_meta = [
            d.document_uid or f"ID:{d.id}"
            for d in docs
            if d.owner.strip().lower() in self._settings.unknown_owner_values
            or not self._access_control.is_scope_valid(_enum_value(d.access_scope))
        ]
        checks.append(
            VerificationCheck(
                name="Missing Metadata Detection",
                passed=len(missing_meta) == 0,
                status_label="PASS" if not missing_meta else "WARNING",
                details=(
                    "No missing owners or invalid access scopes detected."
                    if not missing_meta
                    else f"Review required for missing/unknown metadata on: {', '.join(missing_meta)}"
                ),
            )
        )

        # 7. Access-Boundary Validation & Unauthorized Content Exclusion
        unauthorized_approved = [
            d.document_uid or f"ID:{d.id}"
            for d in docs
            if self._access_control.is_scope_excluded(_enum_value(d.access_scope))
            and _enum_value(d.approval_status) == "approved"
        ]
        rejected_in_approved_dir = []
        approved_root = self._settings.approved_dir.resolve()
        for d in docs:
            if (
                _enum_value(d.approval_status) in {"rejected", "excluded"}
                and d.stored_path
                and approved_root in Path(d.stored_path).resolve().parents
            ):
                rejected_in_approved_dir.append(d.document_uid or f"ID:{d.id}")

        exclusion_issues = unauthorized_approved + rejected_in_approved_dir
        checks.append(
            VerificationCheck(
                name="Unauthorized Document Exclusion",
                passed=len(exclusion_issues) == 0,
                status_label="PASS" if not exclusion_issues else "FAIL",
                details=(
                    "No unauthorized documents are approved and no rejected files reside in approved/."
                    if not exclusion_issues
                    else f"Policy violation detected on: {', '.join(exclusion_issues)}"
                ),
            )
        )

        # 8. Representative Question Coverage
        if q_total == 0:
            checks.append(
                VerificationCheck(
                    name="Representative Question Coverage",
                    passed=False,
                    status_label="PENDING",
                    details="No representative questions have been registered yet.",
                )
            )
        else:
            checks.append(
                VerificationCheck(
                    name="Representative Question Coverage",
                    passed=True,
                    status_label="PASS",
                    details=(
                        f"{q_total} question(s) registered "
                        f"({q_summary['permitted_sources']} answerable, "
                        f"{q_summary['unverified']} unverified, "
                        f"{q_summary['unanswerable']} unanswerable)."
                    ),
                )
            )

        # 9. Question-Source Authorization
        audits = self._question_service.audit_question_sources()
        unauth_refs = [
            a["question_uid"] or f"ID:{a['question_id']}"
            for a in audits
            if "references_unauthorized_document" in a["flags"]
            or "references_rejected_document" in a["flags"]
        ]
        restricted_refs = [
            a["question_uid"] or f"ID:{a['question_id']}"
            for a in audits
            if "references_restricted_document" in a["flags"]
            or "question_requests_restricted_scope" in a["flags"]
        ]
        if unauth_refs or restricted_refs:
            details_parts = []
            if unauth_refs:
                details_parts.append(f"Unauthorized/rejected source refs: {', '.join(unauth_refs)}")
            if restricted_refs:
                details_parts.append(f"Restricted-scope refs: {', '.join(restricted_refs)}")
            checks.append(
                VerificationCheck(
                    name="Question-Source Authorization",
                    passed=len(unauth_refs) == 0,
                    status_label="WARNING" if not unauth_refs else "FAIL",
                    details="; ".join(details_parts),
                )
            )
        else:
            checks.append(
                VerificationCheck(
                    name="Question-Source Authorization",
                    passed=True,
                    status_label="PASS" if q_total > 0 else "PENDING",
                    details=(
                        "No questions reference unauthorized or rejected documents."
                        if q_total > 0
                        else "Pending representative question registration."
                    ),
                )
            )

        # 10. Overall Week 01 Readiness Status
        has_fail = any(c.status_label == "FAIL" for c in checks)
        has_pending = any(c.status_label == "PENDING" for c in checks)
        has_warning = any(c.status_label == "WARNING" for c in checks)

        if has_fail:
            overall_status = "FAIL"
            overall_passed = False
            overall_details = "One or more governance checks failed. Resolve before Week 02."
        elif has_pending:
            overall_status = "PENDING"
            overall_passed = False
            overall_details = "Foundational controls pass, but data evidence is still incomplete."
        elif has_warning:
            overall_status = "WARNING"
            overall_passed = False
            overall_details = "All mandatory checks pass, with warnings requiring reviewer attention."
        else:
            overall_status = "PASS"
            overall_passed = True
            overall_details = "Week 01 governance checks satisfied and ready for Week 02."

        checks.append(
            VerificationCheck(
                name="Overall Week 01 Readiness",
                passed=overall_passed,
                status_label=overall_status,
                details=overall_details,
            )
        )

        return checks
