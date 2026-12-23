"""File format, MIME type, and content-signature validation service.

NOTE: Format acceptance and lightweight header/structural checks do NOT imply
text extraction or comprehensive malware scanning is implemented.
"""

from __future__ import annotations

import io
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from config.settings import AppSettings, get_settings


@dataclass(frozen=True)
class FormatValidationResult:
    """Detailed outcome of checking a file's extension, MIME type, size, and signature."""

    is_valid: bool
    normalized_extension: str
    policy: str
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


class FormatValidator:
    """Validates document extensions, MIME types, sizes, and basic file signatures."""

    def __init__(self, settings: Optional[AppSettings] = None) -> None:
        self._settings = settings or get_settings()

    @property
    def supported_formats(self) -> Tuple[str, ...]:
        """Return configured supported extensions."""
        return self._settings.supported_formats

    @property
    def supported_mime_types(self) -> Dict[str, Tuple[str, ...]]:
        """Return accepted MIME types grouped by extension."""
        return self._settings.supported_mime_types

    @property
    def blocked_formats(self) -> Tuple[str, ...]:
        """Return configured explicitly blocked extensions."""
        return self._settings.blocked_formats

    def normalize_extension(self, value: str) -> str:
        """Extract and normalize a file extension from a filename or extension string."""
        cleaned = value.strip().lower()
        if not cleaned:
            return ""
        if "." in cleaned and not cleaned.startswith("."):
            return Path(cleaned).suffix.lower()
        return cleaned if cleaned.startswith(".") else f".{cleaned}"

    def is_blocked(self, value: str) -> bool:
        """Return True when the extension is explicitly blocked."""
        return self.normalize_extension(value) in self._settings.blocked_formats

    def is_supported(self, value: str) -> bool:
        """Return True when the extension is supported and not blocked."""
        ext = self.normalize_extension(value)
        return ext in self._settings.supported_formats and ext not in self._settings.blocked_formats

    def is_mime_type_valid(self, extension: str, mime_type: Optional[str]) -> bool:
        """Return True when the MIME type matches the extension's allow-list."""
        if not mime_type:
            return True
        ext = self.normalize_extension(extension)
        allowed = self._settings.supported_mime_types.get(ext, ())
        cleaned_mime = mime_type.split(";")[0].strip().lower()
        return cleaned_mime in allowed

    def describe_policy(self, value: str) -> str:
        """Return a human-readable policy classification for an extension."""
        ext = self.normalize_extension(value)
        if not ext:
            return "missing"
        if ext in self._settings.blocked_formats:
            return "blocked"
        if ext in self._settings.supported_formats:
            return "supported"
        return "unsupported"

    def validate_content_signature(
        self,
        extension: str,
        content_bytes: bytes,
    ) -> List[str]:
        """Perform lightweight magic-byte / structural validation without extracting text.

        Does NOT perform comprehensive malware scanning.
        """
        ext = self.normalize_extension(extension)
        errors: List[str] = []

        if not content_bytes:
            errors.append("Uploaded file is empty (0 bytes).")
            return errors

        if ext == ".pdf":
            if not content_bytes.startswith(b"%PDF-"):
                errors.append(
                    "File content does not match PDF header signature ('%PDF-')."
                )
        elif ext in {".docx", ".xlsx"}:
            required_member = "word/document.xml" if ext == ".docx" else "xl/workbook.xml"
            try:
                with zipfile.ZipFile(io.BytesIO(content_bytes), "r") as zf:
                    names = set(zf.namelist())
                    if required_member not in names:
                        errors.append(
                            f"File content is not a valid {ext} structure "
                            f"(missing '{required_member}')."
                        )
            except zipfile.BadZipFile:
                errors.append(
                    f"File content is not a valid Office Open XML container for '{ext}'."
                )
        elif ext in {".txt", ".md", ".csv"}:
            if b"\x00" in content_bytes:
                errors.append(
                    f"Binary NUL bytes detected in '{ext}' file content."
                )
            else:
                try:
                    content_bytes.decode("utf-8-sig")
                except UnicodeDecodeError:
                    errors.append(
                        f"File content for '{ext}' is not valid UTF-8 text."
                    )

        return errors

    def validate_file(
        self,
        filename: str,
        mime_type: Optional[str] = None,
        size_bytes: int = 0,
        content_bytes: Optional[bytes] = None,
    ) -> FormatValidationResult:
        """Validate extension, optional MIME type, size limit, and optional content signature."""
        ext = self.normalize_extension(filename)
        policy = self.describe_policy(filename)
        errors: List[str] = []
        warnings: List[str] = []

        if content_bytes is not None:
            size_bytes = len(content_bytes)

        if policy == "missing":
            errors.append("File has no recognizable extension.")
        elif policy == "blocked":
            errors.append(f"Format '{ext}' is explicitly blocked by security policy.")
        elif policy == "unsupported":
            errors.append(
                f"Format '{ext}' is not supported. Allowed formats: "
                f"{', '.join(self._settings.supported_formats)}."
            )

        if size_bytes > self._settings.max_file_size_bytes:
            limit_mb = self._settings.max_file_size_bytes / (1024 * 1024)
            errors.append(
                f"File size ({size_bytes} bytes) exceeds the {limit_mb:.0f} MB limit."
            )

        if policy == "supported" and mime_type:
            if not self.is_mime_type_valid(ext, mime_type):
                errors.append(
                    f"MIME type '{mime_type}' is not valid for '{ext}' documents."
                )
        elif policy == "supported" and not mime_type:
            warnings.append("MIME type was not supplied; validated by extension only.")

        if policy == "supported" and content_bytes is not None:
            errors.extend(self.validate_content_signature(ext, content_bytes))

        return FormatValidationResult(
            is_valid=len(errors) == 0,
            normalized_extension=ext,
            policy=policy,
            errors=errors,
            warnings=warnings,
        )
