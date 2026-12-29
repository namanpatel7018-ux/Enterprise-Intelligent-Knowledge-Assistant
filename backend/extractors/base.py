"""Base extractor contract and shared archive safety helpers."""

from __future__ import annotations

import zipfile
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Tuple

from backend.models.extraction import ExtractionResult

# Conservative archive-bomb guards for OOXML (.docx / .xlsx) files.
MAX_ARCHIVE_MEMBERS: int = 10_000
MAX_ARCHIVE_UNCOMPRESSED_BYTES: int = 200 * 1024 * 1024  # 200 MB
MAX_ARCHIVE_COMPRESSION_RATIO: float = 100.0


def check_ooxml_archive_safety(file_path: Path) -> None:
    """Validate that a ZIP/OOXML container is not suspiciously large or bomb-like.

    Raises ValueError on corrupted or suspicious archives without extracting files
    to disk.
    """
    if not zipfile.is_zipfile(file_path):
        raise ValueError(f"File '{file_path.name}' is not a valid ZIP/OOXML archive.")

    with zipfile.ZipFile(file_path, "r") as zf:
        infos = zf.infolist()
        if len(infos) > MAX_ARCHIVE_MEMBERS:
            raise ValueError(
                f"Archive '{file_path.name}' exceeds member limit "
                f"({len(infos)} > {MAX_ARCHIVE_MEMBERS})."
            )

        total_uncompressed = 0
        total_compressed = 0
        for info in infos:
            if ".." in info.filename or info.filename.startswith(("/", "\\")):
                raise ValueError(
                    f"Archive '{file_path.name}' contains unsafe member path '{info.filename}'."
                )
            total_uncompressed += max(0, info.file_size)
            total_compressed += max(0, info.compress_size)

        if total_uncompressed > MAX_ARCHIVE_UNCOMPRESSED_BYTES:
            raise ValueError(
                f"Archive '{file_path.name}' uncompressed size ({total_uncompressed} bytes) "
                f"exceeds safety limit ({MAX_ARCHIVE_UNCOMPRESSED_BYTES} bytes)."
            )

        if total_compressed > 0 and (total_uncompressed / total_compressed) > MAX_ARCHIVE_COMPRESSION_RATIO:
            ratio = total_uncompressed / total_compressed
            raise ValueError(
                f"Archive '{file_path.name}' has suspicious compression ratio ({ratio:.1f}x)."
            )


class BaseExtractor(ABC):
    """Abstract interface implemented by every format-specific extractor."""

    name: str = "base"
    version: str = "1.0.0"
    supported_extensions: Tuple[str, ...] = ()

    @abstractmethod
    def extract(self, file_path: Path) -> ExtractionResult:
        """Extract structured text, headings, references, tables, and metadata."""

    def _failed_result(
        self,
        file_path: Path,
        error_message: str,
        warnings: list[str] | None = None,
    ) -> ExtractionResult:
        """Return a controlled failure result without leaking unhandled tracebacks."""
        return ExtractionResult(
            source_filename=file_path.name,
            source_format=file_path.suffix.lower(),
            source_path=str(file_path),
            extractor_name=self.name,
            extractor_version=self.version,
            status="failed",
            error_message=error_message,
            warnings=warnings or [],
        )
