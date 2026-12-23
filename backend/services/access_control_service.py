"""Access boundary evaluation and unauthorized content exclusion service."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Dict, List, Optional, Tuple

from backend.models.document import AccessScope, DocumentRecord
from backend.models.question import QuestionRecord
from config.settings import AppSettings, get_settings


def _enum_value(value: object) -> str:
    return value.value if isinstance(value, Enum) else str(value)


@dataclass(frozen=True)
class AccessBoundaryRule:
    """Definition of an access scope and its governance policy."""

    scope: str
    classification: str
    label: str
    description: str
    allowed_for_rag_later: bool
    requires_owner_approval: bool


@dataclass(frozen=True)
class AccessDecision:
    """Backend policy decision for a document or question access check."""

    allowed: bool
    classification: str
    reason: str


class AccessControlService:
    """Evaluates document access boundaries for Week 01 governance.

    NOTE: This local Week 01 version enforces metadata/policy boundaries only.
    Real enterprise identity/SSO authentication is deferred to later stages.
    """

    def __init__(self, settings: Optional[AppSettings] = None) -> None:
        self._settings = settings or get_settings()

    @property
    def excluded_scopes(self) -> Tuple[str, ...]:
        """Return scopes that are automatically excluded."""
        return self._settings.excluded_access_scopes

    def classify_scope(self, scope: str) -> str:
        """Map storage scope keys to the four governance classifications."""
        val = _enum_value(scope)
        if val == AccessScope.PUBLIC_INTERNAL.value:
            return "PUBLIC"
        if val == AccessScope.DEPARTMENT_ONLY.value:
            return "DEPARTMENT"
        if val in {AccessScope.TEAM_RESTRICTED.value, AccessScope.CONFIDENTIAL.value}:
            return "RESTRICTED"
        if val == AccessScope.UNAUTHORIZED.value:
            return "UNAUTHORIZED"
        return "UNKNOWN"

    def get_boundary_rules(self) -> List[AccessBoundaryRule]:
        """Return the ordered list of documented access boundary definitions."""
        return [
            AccessBoundaryRule(
                scope=AccessScope.PUBLIC_INTERNAL.value,
                classification="PUBLIC",
                label="Public Internal",
                description="Accessible to authorized organization users after explicit approval.",
                allowed_for_rag_later=True,
                requires_owner_approval=True,
            ),
            AccessBoundaryRule(
                scope=AccessScope.DEPARTMENT_ONLY.value,
                classification="DEPARTMENT",
                label="Department Only",
                description="Accessible only to authorized members of the specified department.",
                allowed_for_rag_later=True,
                requires_owner_approval=True,
            ),
            AccessBoundaryRule(
                scope=AccessScope.TEAM_RESTRICTED.value,
                classification="RESTRICTED",
                label="Team Restricted",
                description="Accessible only to explicitly authorized members of a named team.",
                allowed_for_rag_later=True,
                requires_owner_approval=True,
            ),
            AccessBoundaryRule(
                scope=AccessScope.CONFIDENTIAL.value,
                classification="RESTRICTED",
                label="Confidential (Restricted)",
                description="Sensitive material requiring explicit authorization before any future indexing.",
                allowed_for_rag_later=False,
                requires_owner_approval=True,
            ),
            AccessBoundaryRule(
                scope=AccessScope.UNAUTHORIZED.value,
                classification="UNAUTHORIZED",
                label="Unauthorized (Rejected)",
                description="Unapproved, leaked, personal, or prohibited content. Must be rejected and excluded.",
                allowed_for_rag_later=False,
                requires_owner_approval=True,
            ),
        ]

    def is_scope_valid(self, scope: str) -> bool:
        """Return True when the given scope is defined in application configuration."""
        return _enum_value(scope) in self._settings.access_scopes

    def is_scope_excluded(self, scope: str) -> bool:
        """Return True when the scope must be excluded from permitted inventory."""
        return _enum_value(scope) in self._settings.excluded_access_scopes

    def evaluate_scope(self, scope: str) -> Dict[str, object]:
        """Evaluate whether a scope is valid, excluded, or requires approval."""
        val = _enum_value(scope)
        if not self.is_scope_valid(val):
            return {
                "valid": False,
                "excluded": True,
                "classification": "UNKNOWN",
                "reason": f"Undefined access scope: '{val}'.",
            }
        if self.is_scope_excluded(val):
            return {
                "valid": True,
                "excluded": True,
                "classification": "UNAUTHORIZED",
                "reason": f"Access scope '{val}' is UNAUTHORIZED and excluded by policy.",
            }
        classification = self.classify_scope(val)
        return {
            "valid": True,
            "excluded": False,
            "classification": classification,
            "reason": f"Classified as {classification}; requires explicit owner approval.",
        }

    def check_document_access(
        self,
        document: DocumentRecord,
        requested_department: Optional[str] = None,
        is_explicitly_authorized: bool = False,
    ) -> AccessDecision:
        """Enforce backend access boundary policy for a document record."""
        scope_val = _enum_value(document.access_scope)
        status_val = _enum_value(document.approval_status)
        classification = self.classify_scope(scope_val)

        if classification == "UNAUTHORIZED":
            return AccessDecision(
                allowed=False,
                classification=classification,
                reason="Document is UNAUTHORIZED and excluded from approved access.",
            )

        if status_val != "approved":
            return AccessDecision(
                allowed=False,
                classification=classification,
                reason=f"Document status is '{status_val}'; only approved documents are available.",
            )

        if classification == "PUBLIC":
            return AccessDecision(
                allowed=True,
                classification=classification,
                reason="Permitted for authorized organization users.",
            )

        if classification == "DEPARTMENT":
            if (
                requested_department
                and requested_department.strip().lower() == document.department.strip().lower()
            ):
                return AccessDecision(
                    allowed=True,
                    classification=classification,
                    reason=f"Permitted for department '{document.department}'.",
                )
            return AccessDecision(
                allowed=False,
                classification=classification,
                reason=f"Restricted to authorized members of department '{document.department}'.",
            )

        # RESTRICTED
        if is_explicitly_authorized:
            return AccessDecision(
                allowed=True,
                classification=classification,
                reason="Permitted under explicit authorization policy flag.",
            )
        return AccessDecision(
            allowed=False,
            classification=classification,
            reason="Restricted document requires explicit user authorization.",
        )

    def evaluate_question_source(
        self,
        question: QuestionRecord,
        linked_document: Optional[DocumentRecord],
    ) -> Dict[str, object]:
        """Flag questions that reference unauthorized, rejected, or restricted documents."""
        q_scope = _enum_value(question.expected_access_scope)
        q_class = self.classify_scope(q_scope)
        flags: List[str] = []

        if q_class == "UNAUTHORIZED":
            flags.append("question_requests_unauthorized_scope")
        elif q_class == "RESTRICTED":
            flags.append("question_requests_restricted_scope")

        if linked_document is not None:
            doc_scope = _enum_value(linked_document.access_scope)
            doc_status = _enum_value(linked_document.approval_status)
            if self.is_scope_excluded(doc_scope):
                flags.append("references_unauthorized_document")
            if doc_status in {"rejected", "excluded"}:
                flags.append("references_rejected_document")
            elif doc_status == "pending_review":
                flags.append("references_unapproved_document")
            if self.classify_scope(doc_scope) == "RESTRICTED":
                flags.append("references_restricted_document")

        return {
            "question_scope_classification": q_class,
            "is_flagged": len(flags) > 0,
            "flags": flags,
        }
