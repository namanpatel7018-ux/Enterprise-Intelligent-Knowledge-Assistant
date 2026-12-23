"""SQLite repository for enterprise document inventory records."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional

from backend.database.connection import get_connection
from backend.models.document import (
    ApprovalStatus,
    DocumentCreate,
    DocumentRecord,
    DocumentUpdate,
)


def _enum_value(value: object) -> str:
    return value.value if isinstance(value, Enum) else str(value)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class DocumentRepository:
    """Data access layer for the `documents` and `governance_audit_log` tables.

    Uses parameterized SQL queries only and contains no business policy logic.
    """

    def __init__(self, db_path: Optional[Path] = None) -> None:
        self._db_path = Path(db_path) if db_path is not None else None

    @staticmethod
    def _row_to_record(row) -> DocumentRecord:
        keys = set(row.keys())
        return DocumentRecord(
            id=row["id"],
            document_uid=row["document_uid"] if "document_uid" in keys else f"DOC-{row['id']:04d}",
            title=row["title"],
            filename=row["filename"],
            file_format=row["file_format"],
            owner=row["owner"],
            department=row["department"],
            version=row["version"],
            access_scope=row["access_scope"],
            approval_status=row["approval_status"],
            exclusion_reason=row["exclusion_reason"],
            file_size_bytes=row["file_size_bytes"],
            stored_filename=row["stored_filename"] if "stored_filename" in keys else None,
            stored_path=row["stored_path"] if "stored_path" in keys else None,
            original_file_location=(
                row["original_file_location"] if "original_file_location" in keys else None
            ),
            mime_type=row["mime_type"] if "mime_type" in keys else None,
            authorization_note=row["authorization_note"] if "authorization_note" in keys else None,
            decision_by=row["decision_by"] if "decision_by" in keys else None,
            decision_notes=row["decision_notes"] if "decision_notes" in keys else None,
            decision_at=row["decision_at"] if "decision_at" in keys else None,
            is_metadata_only=(
                bool(row["is_metadata_only"]) if "is_metadata_only" in keys else True
            ),
            is_sample=bool(row["is_sample"]),
            notes=row["notes"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def add(
        self,
        document: DocumentCreate,
        approval_status: Optional[str] = None,
        exclusion_reason: Optional[str] = None,
        stored_filename: Optional[str] = None,
        stored_path: Optional[str] = None,
        is_metadata_only: bool = True,
        decision_by: Optional[str] = None,
        decision_notes: Optional[str] = None,
        decision_at: Optional[str] = None,
    ) -> DocumentRecord:
        """Insert a document metadata record and return the persisted model."""
        now = _utc_now_iso()
        status_value = (
            _enum_value(approval_status)
            if approval_status is not None
            else _enum_value(document.approval_status)
        )

        conn = get_connection(self._db_path)
        try:
            with conn:
                cursor = conn.execute(
                    """
                    INSERT INTO documents (
                        title, filename, file_format, owner, department,
                        version, access_scope, approval_status, exclusion_reason,
                        file_size_bytes, stored_filename, stored_path,
                        original_file_location, mime_type, authorization_note,
                        decision_by, decision_notes, decision_at,
                        is_metadata_only, is_sample, notes, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        document.title,
                        document.filename,
                        document.file_format,
                        document.owner,
                        document.department,
                        document.version,
                        _enum_value(document.access_scope),
                        status_value,
                        exclusion_reason,
                        document.file_size_bytes,
                        stored_filename,
                        stored_path,
                        document.original_file_location,
                        document.mime_type,
                        document.authorization_note,
                        decision_by,
                        decision_notes,
                        decision_at,
                        int(is_metadata_only),
                        int(document.is_sample),
                        document.notes,
                        now,
                        now,
                    ),
                )
                doc_id = cursor.lastrowid
                uid = f"DOC-{doc_id:04d}"
                conn.execute(
                    "UPDATE documents SET document_uid = ? WHERE id = ?",
                    (uid, doc_id),
                )
                row = conn.execute(
                    "SELECT * FROM documents WHERE id = ?",
                    (doc_id,),
                ).fetchone()
            return self._row_to_record(row)
        finally:
            conn.close()

    def get_by_id(self, doc_id: int) -> Optional[DocumentRecord]:
        """Fetch a single document record by primary key."""
        conn = get_connection(self._db_path)
        try:
            row = conn.execute(
                "SELECT * FROM documents WHERE id = ?",
                (doc_id,),
            ).fetchone()
            return self._row_to_record(row) if row else None
        finally:
            conn.close()

    def find_duplicate(
        self,
        title: str,
        filename: str,
        version: str,
        exclude_id: Optional[int] = None,
    ) -> Optional[DocumentRecord]:
        """Find an existing non-rejected document with the same title/filename and version."""
        conn = get_connection(self._db_path)
        try:
            if exclude_id is not None:
                row = conn.execute(
                    """
                    SELECT * FROM documents
                    WHERE id != ?
                      AND LOWER(version) = LOWER(?)
                      AND (LOWER(title) = LOWER(?) OR LOWER(filename) = LOWER(?))
                    LIMIT 1
                    """,
                    (exclude_id, version.strip(), title.strip(), filename.strip()),
                ).fetchone()
            else:
                row = conn.execute(
                    """
                    SELECT * FROM documents
                    WHERE LOWER(version) = LOWER(?)
                      AND (LOWER(title) = LOWER(?) OR LOWER(filename) = LOWER(?))
                    LIMIT 1
                    """,
                    (version.strip(), title.strip(), filename.strip()),
                ).fetchone()
            return self._row_to_record(row) if row else None
        finally:
            conn.close()

    def list_all(self, include_sample: bool = True) -> List[DocumentRecord]:
        """Return all registered documents ordered by most recently created."""
        conn = get_connection(self._db_path)
        try:
            if include_sample:
                rows = conn.execute(
                    "SELECT * FROM documents ORDER BY id DESC"
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM documents WHERE is_sample = 0 ORDER BY id DESC"
                ).fetchall()
            return [self._row_to_record(row) for row in rows]
        finally:
            conn.close()

    def search_and_filter(
        self,
        query: Optional[str] = None,
        file_format: Optional[str] = None,
        owner: Optional[str] = None,
        access_scope: Optional[str] = None,
        approval_status: Optional[str] = None,
        include_sample: bool = True,
        approved_only: bool = False,
    ) -> List[DocumentRecord]:
        """Query documents with optional search text and facet filters."""
        clauses: List[str] = []
        params: List[object] = []

        if not include_sample:
            clauses.append("is_sample = 0")

        if approved_only:
            clauses.append("approval_status = 'approved'")
            clauses.append("access_scope != 'unauthorized'")

        if query and query.strip():
            like = f"%{query.strip()}%"
            clauses.append("(title LIKE ? OR filename LIKE ? OR document_uid LIKE ?)")
            params.extend([like, like, like])

        if file_format and file_format != "All":
            clauses.append("LOWER(file_format) = LOWER(?)")
            params.append(file_format)

        if owner and owner.strip() and owner != "All":
            clauses.append("LOWER(owner) LIKE LOWER(?)")
            params.append(f"%{owner.strip()}%")

        if access_scope and access_scope != "All":
            clauses.append("access_scope = ?")
            params.append(access_scope)

        if approval_status and approval_status != "All":
            clauses.append("approval_status = ?")
            params.append(approval_status)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM documents {where_sql} ORDER BY id DESC"

        conn = get_connection(self._db_path)
        try:
            rows = conn.execute(sql, params).fetchall()
            return [self._row_to_record(row) for row in rows]
        finally:
            conn.close()

    def update_metadata(
        self,
        doc_id: int,
        payload: DocumentUpdate,
    ) -> Optional[DocumentRecord]:
        """Update permitted metadata fields for a document record."""
        updates: List[str] = []
        params: List[object] = []

        if payload.title is not None:
            updates.append("title = ?")
            params.append(payload.title)
        if payload.owner is not None:
            updates.append("owner = ?")
            params.append(payload.owner)
        if payload.department is not None:
            updates.append("department = ?")
            params.append(payload.department)
        if payload.version is not None:
            updates.append("version = ?")
            params.append(payload.version)
        if payload.access_scope is not None:
            updates.append("access_scope = ?")
            params.append(_enum_value(payload.access_scope))
        if payload.authorization_note is not None:
            updates.append("authorization_note = ?")
            params.append(payload.authorization_note)
        if payload.notes is not None:
            updates.append("notes = ?")
            params.append(payload.notes)

        if not updates:
            return self.get_by_id(doc_id)

        updates.append("updated_at = ?")
        params.append(_utc_now_iso())
        params.append(doc_id)

        conn = get_connection(self._db_path)
        try:
            with conn:
                conn.execute(
                    f"UPDATE documents SET {', '.join(updates)} WHERE id = ?",
                    params,
                )
                row = conn.execute(
                    "SELECT * FROM documents WHERE id = ?",
                    (doc_id,),
                ).fetchone()
            return self._row_to_record(row) if row else None
        finally:
            conn.close()

    def update_status(
        self,
        doc_id: int,
        approval_status: ApprovalStatus | str,
        exclusion_reason: Optional[str] = None,
        decision_by: Optional[str] = None,
        decision_notes: Optional[str] = None,
        stored_filename: Optional[str] = None,
        stored_path: Optional[str] = None,
    ) -> Optional[DocumentRecord]:
        """Update approval status, decision metadata, and optional storage location."""
        status_value = _enum_value(approval_status)
        now = _utc_now_iso()
        conn = get_connection(self._db_path)
        try:
            with conn:
                if stored_filename is not None and stored_path is not None:
                    conn.execute(
                        """
                        UPDATE documents
                        SET approval_status = ?, exclusion_reason = ?,
                            decision_by = ?, decision_notes = ?, decision_at = ?,
                            stored_filename = ?, stored_path = ?, updated_at = ?
                        WHERE id = ?
                        """,
                        (
                            status_value,
                            exclusion_reason,
                            decision_by,
                            decision_notes,
                            now,
                            stored_filename,
                            stored_path,
                            now,
                            doc_id,
                        ),
                    )
                else:
                    conn.execute(
                        """
                        UPDATE documents
                        SET approval_status = ?, exclusion_reason = ?,
                            decision_by = ?, decision_notes = ?, decision_at = ?,
                            updated_at = ?
                        WHERE id = ?
                        """,
                        (
                            status_value,
                            exclusion_reason,
                            decision_by,
                            decision_notes,
                            now,
                            now,
                            doc_id,
                        ),
                    )
                row = conn.execute(
                    "SELECT * FROM documents WHERE id = ?",
                    (doc_id,),
                ).fetchone()
            return self._row_to_record(row) if row else None
        finally:
            conn.close()

    def record_audit_event(
        self,
        entity_type: str,
        entity_id: int,
        action: str,
        actor: str = "local_reviewer",
        notes: Optional[str] = None,
    ) -> None:
        """Append a non-sensitive governance event to the audit log."""
        conn = get_connection(self._db_path)
        try:
            with conn:
                conn.execute(
                    """
                    INSERT INTO governance_audit_log (
                        entity_type, entity_id, action, actor, notes, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (entity_type, entity_id, action, actor, notes, _utc_now_iso()),
                )
        finally:
            conn.close()

    def count_by_status(self) -> Dict[str, int]:
        """Return document counts grouped by approval_status."""
        conn = get_connection(self._db_path)
        try:
            rows = conn.execute(
                "SELECT approval_status, COUNT(*) AS cnt FROM documents GROUP BY approval_status"
            ).fetchall()
            return {row["approval_status"]: int(row["cnt"]) for row in rows}
        finally:
            conn.close()

    def count_by_scope(self) -> Dict[str, int]:
        """Return document counts grouped by access_scope."""
        conn = get_connection(self._db_path)
        try:
            rows = conn.execute(
                "SELECT access_scope, COUNT(*) AS cnt FROM documents GROUP BY access_scope"
            ).fetchall()
            return {row["access_scope"]: int(row["cnt"]) for row in rows}
        finally:
            conn.close()
