"""Targeted tests for Week 01 cleanup hardening: SQLite FK integrity & full-payload checks."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from backend.database.connection import get_connection
from backend.database.initialization import initialize_database
from backend.models.document import AccessScope, DocumentCreate
from backend.models.question import QuestionCategory, QuestionCreate
from backend.repositories.document_repository import DocumentRepository
from backend.repositories.question_repository import QuestionRepository
from backend.services.format_validator import FormatValidator
from config.settings import AppSettings


def test_questions_foreign_key_enforcement_and_on_delete_set_null(
    initialized_db_path: Path,
) -> None:
    doc_repo = DocumentRepository(initialized_db_path)
    q_repo = QuestionRepository(initialized_db_path)

    conn = get_connection(initialized_db_path)
    try:
        assert conn.execute("PRAGMA foreign_keys;").fetchone()[0] == 1
        fks = conn.execute("PRAGMA foreign_key_list(questions);").fetchall()
        assert any(
            r["table"] == "documents"
            and r["from"] == "target_document_id"
            and r["to"] == "id"
            and r["on_delete"] == "SET NULL"
            for r in fks
        )
    finally:
        conn.close()

    # Valid reference succeeds
    doc = doc_repo.add(
        DocumentCreate(
            title="FK Valid Doc",
            filename="fk_valid.txt",
            file_format=".txt",
            owner="QA Team",
            version="1.0",
            access_scope=AccessScope.PUBLIC_INTERNAL,
            is_sample=True,
        )
    )
    q = q_repo.add(
        QuestionCreate(
            question_text="Does this FK reference persist correctly?",
            category=QuestionCategory.SINGLE_DOCUMENT,
            target_document_id=doc.id,
            is_sample=True,
        )
    )
    assert q.target_document_id == doc.id

    # Invalid reference is rejected by SQLite foreign-key constraint
    with pytest.raises(sqlite3.IntegrityError):
        q_repo.add(
            QuestionCreate(
                question_text="Invalid FK reference should fail?",
                category=QuestionCategory.SINGLE_DOCUMENT,
                target_document_id=999999,
                is_sample=True,
            )
        )

    # Deleting referenced document sets target_document_id to NULL (preserves question)
    conn = get_connection(initialized_db_path)
    try:
        with conn:
            conn.execute("DELETE FROM documents WHERE id = ?", (doc.id,))
    finally:
        conn.close()

    reloaded_q = q_repo.get_by_id(q.id)
    assert reloaded_q is not None
    assert reloaded_q.target_document_id is None


def test_questions_fk_migration_from_legacy_table_preserves_rows(tmp_path: Path) -> None:
    db_path = tmp_path / "legacy_no_fk.db"
    conn = get_connection(db_path)
    try:
        with conn:
            conn.executescript(
                """
                CREATE TABLE documents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    file_format TEXT NOT NULL,
                    owner TEXT NOT NULL,
                    department TEXT NOT NULL DEFAULT 'Unspecified',
                    version TEXT NOT NULL,
                    access_scope TEXT NOT NULL,
                    approval_status TEXT NOT NULL DEFAULT 'pending_review',
                    exclusion_reason TEXT,
                    file_size_bytes INTEGER NOT NULL DEFAULT 0,
                    is_sample INTEGER NOT NULL DEFAULT 0,
                    notes TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE questions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    question_text TEXT NOT NULL,
                    category TEXT NOT NULL,
                    priority TEXT NOT NULL DEFAULT 'medium',
                    expected_access_scope TEXT NOT NULL,
                    target_document_ref TEXT,
                    target_document_id INTEGER,
                    expects_refusal INTEGER NOT NULL DEFAULT 0,
                    is_sample INTEGER NOT NULL DEFAULT 0,
                    notes TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                INSERT INTO documents (
                    id, title, filename, file_format, owner, department,
                    version, access_scope, created_at, updated_at
                ) VALUES (
                    1, 'Valid Doc', 'valid.txt', '.txt', 'Owner', 'Ops',
                    '1.0', 'public_internal', '2026-12-23T00:00:00+00:00', '2026-12-23T00:00:00+00:00'
                );
                INSERT INTO questions (
                    question_text, category, expected_access_scope,
                    target_document_id, created_at, updated_at
                ) VALUES
                    ('Valid linked question?', 'single_document', 'public_internal', 1, '2026-12-23T00:00:00+00:00', '2026-12-23T00:00:00+00:00'),
                    ('Orphaned linked question?', 'single_document', 'public_internal', 42, '2026-12-23T00:00:00+00:00', '2026-12-23T00:00:00+00:00');
                """
            )
    finally:
        conn.close()

    initialize_database(db_path)

    q_repo = QuestionRepository(db_path)
    questions = sorted(q_repo.list_all(), key=lambda r: r.id)
    assert len(questions) == 2
    assert questions[0].target_document_id == 1
    assert questions[1].target_document_id is None


@pytest.mark.parametrize("ext,mime", [(".txt", "text/plain"), (".md", "text/markdown"), (".csv", "text/csv")])
def test_full_payload_validation_catches_nul_and_invalid_utf8_past_8kb(
    temp_settings: AppSettings,
    ext: str,
    mime: str,
) -> None:
    validator = FormatValidator(temp_settings)
    prefix = b"a" * 10000

    valid_res = validator.validate_file(
        f"clean{ext}",
        mime_type=mime,
        content_bytes=prefix + b"clean ending",
    )
    assert valid_res.is_valid is True

    nul_res = validator.validate_file(
        f"late_nul{ext}",
        mime_type=mime,
        content_bytes=prefix + b"\x00tail",
    )
    assert nul_res.is_valid is False
    assert any("NUL bytes" in e for e in nul_res.errors)

    bad_utf8_res = validator.validate_file(
        f"late_bad_utf8{ext}",
        mime_type=mime,
        content_bytes=prefix + b"\xff\xfetail",
    )
    assert bad_utf8_res.is_valid is False
    assert any("UTF-8" in e for e in bad_utf8_res.errors)
