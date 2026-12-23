"""Idempotent SQLite schema initialization with backward-compatible migrations."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from backend.database.connection import get_connection

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    document_uid TEXT,
    title TEXT NOT NULL,
    filename TEXT NOT NULL,
    file_format TEXT NOT NULL,
    owner TEXT NOT NULL,
    department TEXT NOT NULL DEFAULT 'Unspecified',
    version TEXT NOT NULL,
    access_scope TEXT NOT NULL,
    approval_status TEXT NOT NULL DEFAULT 'pending_review',
    exclusion_reason TEXT,
    file_size_bytes INTEGER NOT NULL DEFAULT 0 CHECK (file_size_bytes >= 0),
    stored_filename TEXT,
    stored_path TEXT,
    original_file_location TEXT,
    mime_type TEXT,
    authorization_note TEXT,
    decision_by TEXT,
    decision_notes TEXT,
    decision_at TEXT,
    is_metadata_only INTEGER NOT NULL DEFAULT 1 CHECK (is_metadata_only IN (0, 1)),
    is_sample INTEGER NOT NULL DEFAULT 0 CHECK (is_sample IN (0, 1)),
    notes TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_documents_access_scope
    ON documents (access_scope);

CREATE INDEX IF NOT EXISTS idx_documents_approval_status
    ON documents (approval_status);

CREATE INDEX IF NOT EXISTS idx_documents_file_format
    ON documents (file_format);

CREATE TABLE IF NOT EXISTS questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    question_uid TEXT,
    question_text TEXT NOT NULL,
    category TEXT NOT NULL,
    priority TEXT NOT NULL DEFAULT 'medium',
    expected_access_scope TEXT NOT NULL,
    target_document_ref TEXT,
    target_document_id INTEGER,
    expected_answer_notes TEXT,
    status TEXT NOT NULL DEFAULT 'unverified',
    expects_refusal INTEGER NOT NULL DEFAULT 0 CHECK (expects_refusal IN (0, 1)),
    is_sample INTEGER NOT NULL DEFAULT 0 CHECK (is_sample IN (0, 1)),
    notes TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (target_document_id) REFERENCES documents (id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_questions_category
    ON questions (category);

CREATE INDEX IF NOT EXISTS idx_questions_priority
    ON questions (priority);

CREATE TABLE IF NOT EXISTS governance_audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    entity_type TEXT NOT NULL,
    entity_id INTEGER NOT NULL,
    action TEXT NOT NULL,
    actor TEXT NOT NULL DEFAULT 'local_reviewer',
    notes TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS schema_metadata (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""

# Backward-compatible column additions for existing Week 01 Stage 1 databases.
MIGRATION_COLUMNS: Dict[str, List[Tuple[str, str]]] = {
    "documents": [
        ("document_uid", "TEXT"),
        ("stored_filename", "TEXT"),
        ("stored_path", "TEXT"),
        ("original_file_location", "TEXT"),
        ("mime_type", "TEXT"),
        ("authorization_note", "TEXT"),
        ("decision_by", "TEXT"),
        ("decision_notes", "TEXT"),
        ("decision_at", "TEXT"),
        ("is_metadata_only", "INTEGER NOT NULL DEFAULT 1"),
    ],
    "questions": [
        ("question_uid", "TEXT"),
        ("target_document_id", "INTEGER"),
        ("expected_answer_notes", "TEXT"),
        ("status", "TEXT NOT NULL DEFAULT 'unverified'"),
    ],
}


def _existing_columns(conn: sqlite3.Connection, table_name: str) -> set[str]:
    rows = conn.execute(f"PRAGMA table_info({table_name});").fetchall()
    return {str(row["name"]) for row in rows}


def _apply_migrations(conn: sqlite3.Connection) -> List[str]:
    """Add missing columns safely without dropping or altering existing data."""
    applied: List[str] = []
    for table_name, columns in MIGRATION_COLUMNS.items():
        existing = _existing_columns(conn, table_name)
        for col_name, col_def in columns:
            if col_name not in existing:
                conn.execute(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_def};")
                applied.append(f"{table_name}.{col_name}")

    # Create indexes that depend on migrated columns.
    conn.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_documents_uid "
        "ON documents (document_uid) WHERE document_uid IS NOT NULL;"
    )
    conn.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_questions_uid "
        "ON questions (question_uid) WHERE question_uid IS NOT NULL;"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_questions_status ON questions (status);"
    )
    return applied


def _has_questions_document_fk(conn: sqlite3.Connection) -> bool:
    """Return True when `questions.target_document_id` has a foreign key to `documents(id)`."""
    rows = conn.execute("PRAGMA foreign_key_list(questions);").fetchall()
    return any(
        row["table"] == "documents"
        and row["from"] == "target_document_id"
        and row["to"] == "id"
        for row in rows
    )


def _ensure_questions_foreign_key(conn: sqlite3.Connection) -> bool:
    """Safely rebuild `questions` to enforce FK to `documents(id)` ON DELETE SET NULL.

    Preserves all existing rows. Any pre-existing orphaned `target_document_id`
    is normalized to NULL so the migration succeeds cleanly without losing questions.
    Returns True if the rebuild migration ran.
    """
    if _has_questions_document_fk(conn):
        return False

    conn.execute("PRAGMA foreign_keys = OFF;")
    try:
        conn.executescript(
            """
            CREATE TABLE questions_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                question_uid TEXT,
                question_text TEXT NOT NULL,
                category TEXT NOT NULL,
                priority TEXT NOT NULL DEFAULT 'medium',
                expected_access_scope TEXT NOT NULL,
                target_document_ref TEXT,
                target_document_id INTEGER,
                expected_answer_notes TEXT,
                status TEXT NOT NULL DEFAULT 'unverified',
                expects_refusal INTEGER NOT NULL DEFAULT 0 CHECK (expects_refusal IN (0, 1)),
                is_sample INTEGER NOT NULL DEFAULT 0 CHECK (is_sample IN (0, 1)),
                notes TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (target_document_id) REFERENCES documents (id) ON DELETE SET NULL
            );

            INSERT INTO questions_new (
                id, question_uid, question_text, category, priority,
                expected_access_scope, target_document_ref, target_document_id,
                expected_answer_notes, status, expects_refusal, is_sample,
                notes, created_at, updated_at
            )
            SELECT
                id,
                question_uid,
                question_text,
                category,
                priority,
                expected_access_scope,
                target_document_ref,
                CASE
                    WHEN target_document_id IS NOT NULL
                         AND target_document_id IN (SELECT id FROM documents)
                    THEN target_document_id
                    ELSE NULL
                END,
                expected_answer_notes,
                status,
                expects_refusal,
                is_sample,
                notes,
                created_at,
                updated_at
            FROM questions;

            DROP TABLE questions;
            ALTER TABLE questions_new RENAME TO questions;

            CREATE INDEX IF NOT EXISTS idx_questions_category
                ON questions (category);
            CREATE INDEX IF NOT EXISTS idx_questions_priority
                ON questions (priority);
            CREATE INDEX IF NOT EXISTS idx_questions_status
                ON questions (status);
            CREATE UNIQUE INDEX IF NOT EXISTS idx_questions_uid
                ON questions (question_uid) WHERE question_uid IS NOT NULL;
            """
        )
    finally:
        conn.execute("PRAGMA foreign_keys = ON;")
    return True


def initialize_database(db_path: Optional[Path] = None) -> Path:
    """Safely initialize SQLite tables, indexes, and additive migrations.

    Returns the resolved path to the initialized database file.
    """
    conn = get_connection(db_path)
    try:
        with conn:
            conn.executescript(SCHEMA_SQL)
            _apply_migrations(conn)
        # Table rebuild migration toggles foreign_keys PRAGMA outside a transaction.
        _ensure_questions_foreign_key(conn)
        with conn:
            conn.execute(
                """
                INSERT INTO schema_metadata (key, value)
                VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                ("schema_version", "0.3.0-week01-hardened"),
            )
            conn.execute(
                """
                INSERT OR IGNORE INTO schema_metadata (key, value)
                VALUES (?, ?)
                """,
                ("initialized_scope", "week01_foundation"),
            )
        row = conn.execute("PRAGMA database_list;").fetchone()
        resolved = Path(row["file"]) if row and row["file"] else Path(db_path or "")
        return resolved
    finally:
        conn.close()
