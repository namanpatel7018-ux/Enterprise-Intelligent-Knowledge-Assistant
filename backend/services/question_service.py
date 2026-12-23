"""Business service for managing the Week 01 representative question set."""

from __future__ import annotations

from enum import Enum
from typing import Dict, List, Optional

from backend.models.document import DocumentRecord
from backend.models.question import (
    QuestionCreate,
    QuestionRecord,
    QuestionStatus,
    QuestionUpdate,
)
from backend.repositories.document_repository import DocumentRepository
from backend.repositories.question_repository import QuestionRepository
from backend.services.access_control_service import AccessControlService


def _enum_value(value: object) -> str:
    return value.value if isinstance(value, Enum) else str(value)


class QuestionService:
    """Validates, links, and persists representative evaluation questions."""

    def __init__(
        self,
        repository: Optional[QuestionRepository] = None,
        document_repository: Optional[DocumentRepository] = None,
        access_control: Optional[AccessControlService] = None,
    ) -> None:
        self._repository = repository or QuestionRepository()
        self._document_repository = document_repository or DocumentRepository()
        self._access_control = access_control or AccessControlService()

    def _validate_target_document(
        self,
        target_document_id: Optional[int],
    ) -> Optional[DocumentRecord]:
        if target_document_id is None:
            return None
        doc = self._document_repository.get_by_id(target_document_id)
        if doc is None:
            raise ValueError(
                f"Referenced document ID {target_document_id} does not exist."
            )
        return doc

    def register_question(self, payload: QuestionCreate) -> QuestionRecord:
        """Validate expected access scope and source reference, then persist."""
        if not self._access_control.is_scope_valid(payload.expected_access_scope):
            raise ValueError(
                f"Invalid expected access scope: '{payload.expected_access_scope}'."
            )

        linked_doc = self._validate_target_document(payload.target_document_id)
        if linked_doc is not None and not payload.target_document_ref:
            payload = payload.model_copy(
                update={"target_document_ref": f"{linked_doc.document_uid} — {linked_doc.title}"}
            )

        return self._repository.add(payload)

    def update_question(
        self,
        question_id: int,
        payload: QuestionUpdate,
    ) -> Optional[QuestionRecord]:
        """Update an existing representative question with validation."""
        if (
            payload.expected_access_scope is not None
            and not self._access_control.is_scope_valid(payload.expected_access_scope)
        ):
            raise ValueError(
                f"Invalid expected access scope: '{payload.expected_access_scope}'."
            )
        if payload.target_document_id is not None:
            self._validate_target_document(payload.target_document_id)
        return self._repository.update(question_id, payload)

    def delete_question(self, question_id: int) -> bool:
        """Delete a representative question by ID."""
        return self._repository.delete(question_id)

    def get_question(self, question_id: int) -> Optional[QuestionRecord]:
        """Fetch a single representative question by ID."""
        return self._repository.get_by_id(question_id)

    def list_questions(self, include_sample: bool = True) -> List[QuestionRecord]:
        """Return all registered representative questions."""
        return self._repository.list_all(include_sample=include_sample)

    def search_questions(
        self,
        query: Optional[str] = None,
        category: Optional[str] = None,
        status: Optional[str] = None,
        access_scope: Optional[str] = None,
        include_sample: bool = True,
    ) -> List[QuestionRecord]:
        """Search and filter representative questions."""
        return self._repository.search_and_filter(
            query=query,
            category=category,
            status=status,
            access_scope=access_scope,
            include_sample=include_sample,
        )

    def audit_question_sources(self) -> List[Dict[str, object]]:
        """Evaluate every question against its linked document and access rules."""
        questions = self._repository.list_all(include_sample=True)
        results: List[Dict[str, object]] = []
        for q in questions:
            linked_doc = (
                self._document_repository.get_by_id(q.target_document_id)
                if q.target_document_id is not None
                else None
            )
            evaluation = self._access_control.evaluate_question_source(q, linked_doc)
            results.append(
                {
                    "question_id": q.id,
                    "question_uid": q.question_uid,
                    "is_flagged": evaluation["is_flagged"],
                    "flags": evaluation["flags"],
                    "classification": evaluation["question_scope_classification"],
                }
            )
        return results

    def get_summary_metrics(self) -> Dict[str, object]:
        """Return summary counts for dashboard and question set views."""
        total = self._repository.count_total()
        by_category = self._repository.count_by_category()
        by_status = self._repository.count_by_status()
        audits = self.audit_question_sources()

        questions = self._repository.list_all(include_sample=True)
        permitted_source_count = 0
        for q in questions:
            if (
                not q.expects_refusal
                and not self._access_control.is_scope_excluded(q.expected_access_scope)
                and _enum_value(q.status) == QuestionStatus.ANSWERABLE.value
            ):
                permitted_source_count += 1

        return {
            "total": total,
            "by_category": by_category,
            "by_status": by_status,
            "permitted_sources": permitted_source_count,
            "unanswerable": by_status.get(QuestionStatus.UNANSWERABLE.value, 0),
            "unverified": by_status.get(QuestionStatus.UNVERIFIED.value, 0),
            "flagged_sources": sum(1 for a in audits if a["is_flagged"]),
        }
