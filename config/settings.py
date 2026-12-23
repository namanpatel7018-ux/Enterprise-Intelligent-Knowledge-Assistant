"""Centralized application configuration for Week 01 governance workspace."""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Dict, Final, Tuple

# Base directory resolved dynamically relative to this file.
BASE_DIR: Final[Path] = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class AppSettings:
    """Immutable application settings shared across backend and frontend."""

    app_name: str = "Enterprise Intelligent Knowledge Assistant"
    app_subtitle: str = "Document Governance & Access Boundary Workspace"
    app_version: str = "0.2.0-week01-stage2"
    current_week: str = "Week 01"
    environment: str = "local"

    base_dir: Path = BASE_DIR
    data_dir: Path = field(default_factory=lambda: BASE_DIR / "data")
    database_dir: Path = field(default_factory=lambda: BASE_DIR / "data" / "database")
    database_path: Path = field(
        default_factory=lambda: BASE_DIR / "data" / "database" / "knowledge_assistant.db"
    )
    uploads_dir: Path = field(default_factory=lambda: BASE_DIR / "data" / "uploads")
    approved_dir: Path = field(default_factory=lambda: BASE_DIR / "data" / "approved")
    rejected_dir: Path = field(default_factory=lambda: BASE_DIR / "data" / "rejected")
    sample_dir: Path = field(default_factory=lambda: BASE_DIR / "data" / "sample")
    assets_dir: Path = field(default_factory=lambda: BASE_DIR / "assets")
    styles_path: Path = field(default_factory=lambda: BASE_DIR / "assets" / "styles" / "main.css")

    # Week 01 supported enterprise document formats (lowercase, dot-prefixed)
    # NOTE: Format acceptance does NOT imply text extraction is implemented.
    supported_formats: Tuple[str, ...] = (
        ".pdf",
        ".docx",
        ".txt",
        ".md",
        ".csv",
        ".xlsx",
    )

    # Accepted MIME types per supported extension (where provided by uploader/OS)
    supported_mime_types: Dict[str, Tuple[str, ...]] = field(
        default_factory=lambda: {
            ".pdf": ("application/pdf", "application/x-pdf"),
            ".docx": (
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                "application/octet-stream",
            ),
            ".txt": ("text/plain",),
            ".md": ("text/markdown", "text/x-markdown", "text/plain"),
            ".csv": ("text/csv", "application/csv", "text/plain", "application/vnd.ms-excel"),
            ".xlsx": (
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                "application/octet-stream",
            ),
        }
    )

    # Explicitly disallowed formats / high-risk extensions
    blocked_formats: Tuple[str, ...] = (
        ".exe",
        ".bat",
        ".cmd",
        ".ps1",
        ".sh",
        ".dll",
        ".zip",
        ".rar",
        ".7z",
        ".js",
        ".vbs",
    )

    # Maximum file size permitted for upload and registration (bytes) — 25 MB
    max_file_size_bytes: int = 25 * 1024 * 1024

    # Permitted access scopes ordered from broadest to most restricted.
    # Preserves Stage 1 keys while mapping to governance classifications:
    #   PUBLIC -> public_internal
    #   DEPARTMENT -> department_only
    #   RESTRICTED -> team_restricted, confidential
    #   UNAUTHORIZED -> unauthorized
    access_scopes: Tuple[str, ...] = (
        "public_internal",
        "department_only",
        "team_restricted",
        "confidential",
        "unauthorized",
    )

    # Access scopes that are automatically rejected/excluded from approved collection
    excluded_access_scopes: Tuple[str, ...] = ("unauthorized",)

    # Placeholder owner strings treated as unknown/missing
    unknown_owner_values: Tuple[str, ...] = (
        "unknown",
        "tbd",
        "n/a",
        "none",
        "unassigned",
        "unspecified",
    )

    # Default question categories (includes Stage 1 + Stage 2 coverage)
    question_categories: Tuple[str, ...] = (
        "single_document",
        "multi_document",
        "policy_question",
        "ambiguous",
        "no_supporting_evidence",
        "restricted_access_attempt",
        "policy_lookup",
        "procedure_steps",
        "compliance_boundary",
        "comparison",
        "summarization",
        "out_of_scope_exclusion",
    )

    def ensure_directories(self) -> None:
        """Create required local storage directories if they do not exist."""
        for directory in (
            self.data_dir,
            self.database_dir,
            self.uploads_dir,
            self.approved_dir,
            self.rejected_dir,
            self.sample_dir,
        ):
            directory.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> AppSettings:
    """Return the cached singleton application settings instance."""
    return AppSettings()
