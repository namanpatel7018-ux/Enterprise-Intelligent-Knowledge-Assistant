"""SQLite repository for representative evaluation questions."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional

from backend.database.connection import get_connection
from backend.models.question import QuestionCreate, QuestionRecord, QuestionUpdate


def _enum_value(value: object) -> str:
    return value.value if isinstance(value, Enum) else str(value)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class QuestionRepository:
    """Data access layer for the `questions` table."""

    def __init__(self, db_path: Optional[Path] = None) -> None:
        self._db_path = Path(db_path) if db_path is not None else None

    @staticmethod
    def _row_to_record(row) -> QuestionRecord:
        keys = set(row.keys())
        return QuestionRecord(
            id=row["id"],
            question_uid=row["question_uid"] if "question_uid" in keys else f"QST-{row['id']:04d}",
            question_text=row["question_text"],
            category=row["category"],
            priority=row["priority"],
            expected_access_scope=row["expected_access_scope"],
            target_document_ref=row["target_document_ref"],
            target_document_id=row["target_document_id"] if "target_document_id" in keys else None,
            expected_answer_notes=(
                row["expected_answer_notes"] if "expected_answer_notes" in keys else None
            ),
            status=row["status"] if "status" in keys and row["status"] else "unverified",
            expects_refusal=bool(row["expects_refusal"]),
            is_sample=bool(row["is_sample"]),
            notes=row["notes"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def add(self, question: QuestionCreate) -> QuestionRecord:
        """Insert a representative question and return the persisted record."""
        now = _utc_now_iso()
        conn = get_connection(self._db_path)
        try:
            with conn:
                cursor = conn.execute(
                    """
                    INSERT INTO questions (
                        question_text, category, priority, expected_access_scope,
                        target_document_ref, target_document_id, expected_answer_notes,
                        status, expects_refusal, is_sample, notes, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        question.question_text,
                        _enum_value(question.category),
                        _enum_value(question.priority),
                        question.expected_access_scope,
                        question.target_document_ref,
                        question.target_document_id,
                        question.expected_answer_notes,
                        _enum_value(question.status),
                        int(question.expects_refusal),
                        int(question.is_sample),
                        question.notes,
                        now,
                        now,
                    ),
                )
                qid = cursor.lastrowid
                conn.execute(
                    "UPDATE questions SET question_uid = ? WHERE id = ?",
                    (f"QST-{qid:04d}", qid),
                )
                row = conn.execute(
                    "SELECT * FROM questions WHERE id = ?",
                    (qid,),
                ).fetchone()
            return self._row_to_record(row)
        finally:
            conn.close()

    def get_by_id(self, question_id: int) -> Optional[QuestionRecord]:
        """Fetch a single representative question by primary key."""
        conn = get_connection(self._db_path)
        try:
            row = conn.execute(
                "SELECT * FROM questions WHERE id = ?",
                (question_id,),
            ).fetchone()
            return self._row_to_record(row) if row else None
        finally:
            conn.close()

    def update(self, question_id: int, payload: QuestionUpdate) -> Optional[QuestionRecord]:
        """Update editable fields for an existing representative question."""
        updates: List[str] = []
        params: List[object] = []

        if payload.question_text is not None:
            updates.append("question_text = ?")
            params.append(payload.question_text)
        if payload.category is not None:
            updates.append("category = ?")
            params.append(_enum_value(payload.category))
        if payload.priority is not None:
            updates.append("priority = ?")
            params.append(_enum_value(payload.priority))
        if payload.expected_access_scope is not None:
            updates.append("expected_access_scope = ?")
            params.append(payload.expected_access_scope)
        if payload.target_document_ref is not None:
            updates.append("target_document_ref = ?")
            params.append(payload.target_document_ref)
        if payload.target_document_id is not None:
            updates.append("target_document_id = ?")
            params.append(payload.target_document_id)
        if payload.expected_answer_notes is not None:
            updates.append("expected_answer_notes = ?")
            params.append(payload.expected_answer_notes)
        if payload.status is not None:
            updates.append("status = ?")
            params.append(_enum_value(payload.status))
        if payload.expects_refusal is not None:
            updates.append("expects_refusal = ?")
            params.append(int(payload.expects_refusal))
        if payload.notes is not None:
            updates.append("notes = ?")
            params.append(payload.notes)

        if not updates:
            return self.get_by_id(question_id)

        updates.append("updated_at = ?")
        params.append(_utc_now_iso())
        params.append(question_id)

        conn = get_connection(self._db_path)
        try:
            with conn:
                conn.execute(
                    f"UPDATE questions SET {', '.join(updates)} WHERE id = ?",
                    params,
                )
                row = conn.execute(
                    "SELECT * FROM questions WHERE id = ?",
                    (question_id,),
                ).fetchone()
            return self._row_to_record(row) if row else None
        finally:
            conn.close()

    def delete(self, question_id: int) -> bool:
        """Delete a representative question by ID. Returns True if deleted."""
        conn = get_connection(self._db_path)
        try:
            with conn:
                cursor = conn.execute(
                    "DELETE FROM questions WHERE id = ?",
                    (question_id,),
                )
            return cursor.rowcount > 0
        finally:
            conn.close()

    def list_all(self, include_sample: bool = True) -> List[QuestionRecord]:
        """Return all registered questions ordered by most recently created."""
        conn = get_connection(self._db_path)
        try:
            if include_sample:
                rows = conn.execute(
                    "SELECT * FROM questions ORDER BY id DESC"
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM questions WHERE is_sample = 0 ORDER BY id DESC"
                ).fetchall()
            return [self._row_to_record(row) for row in rows]
        finally:
            conn.close()

    def search_and_filter(
        self,
        query: Optional[str] = None,
        category: Optional[str] = None,
        status: Optional[str] = None,
        access_scope: Optional[str] = None,
        include_sample: bool = True,
    ) -> List[QuestionRecord]:
        """Search and filter representative questions."""
        clauses: List[str] = []
        params: List[object] = []

        if not include_sample:
            clauses.append("is_sample = 0")

        if query and query.strip():
            like = f"%{query.strip()}%"
            clauses.append("(question_text LIKE ? OR question_uid LIKE ? OR target_document_ref LIKE ?)")
            params.extend([like, like, like])

        if category and category != "All":
            clauses.append("category = ?")
            params.append(category)

        if status and status != "All":
            clauses.append("status = ?")
            params.append(status)

        if access_scope and access_scope != "All":
            clauses.append("expected_access_scope = ?")
            params.append(access_scope)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        conn = get_connection(self._db_path)
        try:
            rows = conn.execute(
                f"SELECT * FROM questions {where_sql} ORDER BY id DESC",
                params,
            ).fetchall()
            return [self._row_to_record(row) for row in rows]
        finally:
            conn.close()

    def count_by_category(self) -> Dict[str, int]:
        """Return question counts grouped by category."""
        conn = get_connection(self._db_path)
        try:
            rows = conn.execute(
                "SELECT category, COUNT(*) AS cnt FROM questions GROUP BY category"
            ).fetchall()
            return {row["category"]: int(row["cnt"]) for row in rows}
        finally:
            conn.close()

    def count_by_status(self) -> Dict[str, int]:
        """Return question counts grouped by verification status."""
        conn = get_connection(self._db_path)
        try:
            rows = conn.execute(
                "SELECT status, COUNT(*) AS cnt FROM questions GROUP BY status"
            ).fetchall()
            return {row["status"]: int(row["cnt"]) for row in rows}
        finally:
            conn.close()

    def count_total(self) -> int:
        """Return the total number of registered questions."""
        conn = get_connection(self._db_path)
        try:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM questions").fetchone()
            return int(row["cnt"]) if row else 0
        finally:
            conn.close()
