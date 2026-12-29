"""Plain-text (.txt) extractor preserving paragraph order and line references."""

from __future__ import annotations

from pathlib import Path
from typing import List

from backend.extractors.base import BaseExtractor
from backend.models.extraction import ExtractedSection, ExtractionResult


class TxtExtractor(BaseExtractor):
    """Extracts UTF-8 plain text grouped into paragraphs with line spans."""

    name = "txt_extractor"
    version = "1.0.0"
    supported_extensions = (".txt",)

    def extract(self, file_path: Path) -> ExtractionResult:
        if not file_path.exists():
            return self._failed_result(file_path, f"File not found: '{file_path.name}'.")

        raw = file_path.read_bytes()
        if not raw:
            return ExtractionResult(
                source_filename=file_path.name,
                source_format=file_path.suffix.lower() or ".txt",
                source_path=str(file_path),
                embedded_metadata={"size_bytes": 0, "line_count": 0, "paragraph_count": 0},
                extractor_name=self.name,
                extractor_version=self.version,
                status="empty",
                warnings=["Document is empty (0 bytes)."],
            )

        if b"\x00" in raw:
            return self._failed_result(
                file_path,
                "Binary NUL bytes detected in plain-text document.",
            )

        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            return self._failed_result(
                file_path,
                f"Invalid UTF-8 encoding in plain-text document: {exc}",
            )

        lines = text.splitlines()
        sections: List[ExtractedSection] = []
        para_lines: List[str] = []
        para_start = 1
        para_idx = 0

        def _flush(end_line: int) -> None:
            nonlocal para_idx, para_lines
            if not para_lines:
                return
            joined = "\n".join(para_lines).strip()
            if joined:
                sections.append(
                    ExtractedSection(
                        order_index=len(sections),
                        paragraph_index=para_idx,
                        line_start=para_start,
                        line_end=end_line,
                        text=joined,
                    )
                )
                para_idx += 1
            para_lines = []

        for line_no, line in enumerate(lines, start=1):
            if not line.strip():
                _flush(line_no - 1)
            else:
                if not para_lines:
                    para_start = line_no
                para_lines.append(line)
        _flush(len(lines))

        full_text = "\n\n".join(s.text for s in sections)
        status = "success" if full_text.strip() else "empty"
        warnings = ["No non-whitespace text found."] if status == "empty" else []

        return ExtractionResult(
            source_filename=file_path.name,
            source_format=file_path.suffix.lower() or ".txt",
            source_path=str(file_path),
            embedded_metadata={
                "encoding": "utf-8",
                "size_bytes": len(raw),
                "line_count": len(lines),
                "paragraph_count": len(sections),
                "char_count": len(full_text),
            },
            sections=sections,
            full_text=full_text,
            warnings=warnings,
            extractor_name=self.name,
            extractor_version=self.version,
            status=status,
        )
