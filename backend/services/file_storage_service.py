"""Safe local file storage service for uploads, approved, and rejected zones.

Handles filename sanitization, unique naming, size validation, and controlled
zone moves. Does NOT parse, extract text from, or index file contents.
"""

from __future__ import annotations

import re
import shutil
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from config.settings import AppSettings, get_settings

_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


@dataclass(frozen=True)
class StoredFileInfo:
    """Metadata describing a file saved in a local storage zone."""

    stored_filename: str
    stored_path: Path
    zone: str
    size_bytes: int


class FileStorageService:
    """Manages raw file persistence across `uploads/`, `approved/`, and `rejected/`."""

    def __init__(self, settings: Optional[AppSettings] = None) -> None:
        self._settings = settings or get_settings()
        self._settings.ensure_directories()

    @staticmethod
    def sanitize_filename(raw_filename: str) -> str:
        """Strip path components and replace unsafe characters with underscores."""
        base_name = Path(raw_filename.replace("\\", "/")).name.strip()
        if not base_name or base_name in {".", ".."}:
            return "document"
        cleaned = _SAFE_NAME_RE.sub("_", base_name).strip("._")
        return cleaned or "document"

    def _zone_dir(self, zone: str) -> Path:
        mapping = {
            "uploads": self._settings.uploads_dir,
            "approved": self._settings.approved_dir,
            "rejected": self._settings.rejected_dir,
            "sample": self._settings.sample_dir,
        }
        if zone not in mapping:
            raise ValueError(f"Unknown storage zone: '{zone}'.")
        target = mapping[zone]
        target.mkdir(parents=True, exist_ok=True)
        return target

    def save_bytes(
        self,
        original_filename: str,
        content: bytes,
        zone: str = "uploads",
    ) -> StoredFileInfo:
        """Write raw bytes to the given storage zone using a unique safe filename.

        Never overwrites an existing file and enforces the configured size limit.
        """
        size_bytes = len(content)
        if size_bytes > self._settings.max_file_size_bytes:
            limit_mb = self._settings.max_file_size_bytes / (1024 * 1024)
            raise ValueError(
                f"File size ({size_bytes} bytes) exceeds the {limit_mb:.0f} MB limit."
            )

        safe_name = self.sanitize_filename(original_filename)
        unique_prefix = uuid.uuid4().hex[:10]
        stored_filename = f"{unique_prefix}_{safe_name}"
        target_dir = self._zone_dir(zone)
        target_path = (target_dir / stored_filename).resolve()

        # Defensive path-containment check.
        if target_dir.resolve() not in target_path.parents:
            raise ValueError("Resolved storage path escapes target directory.")

        # Exclusive creation ensures existing files are never overwritten.
        with target_path.open("xb") as fh:
            fh.write(content)

        return StoredFileInfo(
            stored_filename=stored_filename,
            stored_path=target_path,
            zone=zone,
            size_bytes=size_bytes,
        )

    def move_to_zone(self, current_path: str | Path, target_zone: str) -> StoredFileInfo:
        """Move an existing stored file safely into `approved`, `rejected`, or `uploads`."""
        source = Path(current_path).resolve()
        if not source.exists():
            raise FileNotFoundError(f"Stored file not found: '{source.name}'.")

        allowed_roots = [
            self._settings.uploads_dir.resolve(),
            self._settings.approved_dir.resolve(),
            self._settings.rejected_dir.resolve(),
            self._settings.sample_dir.resolve(),
        ]
        if not any(root in source.parents for root in allowed_roots):
            raise ValueError("Refusing to move file outside managed storage directories.")

        dest_dir = self._zone_dir(target_zone).resolve()
        dest_path = dest_dir / source.name

        if dest_path.resolve() == source:
            return StoredFileInfo(
                stored_filename=source.name,
                stored_path=source,
                zone=target_zone,
                size_bytes=source.stat().st_size,
            )

        if dest_path.exists():
            dest_name = f"{uuid.uuid4().hex[:6]}_{source.name}"
            dest_path = dest_dir / dest_name

        shutil.move(str(source), str(dest_path))
        return StoredFileInfo(
            stored_filename=dest_path.name,
            stored_path=dest_path,
            zone=target_zone,
            size_bytes=dest_path.stat().st_size,
        )
