"""Markdown (.md) extractor preserving ATX/Setext headings, order, and tables."""

from __future__ import annotations

import re
from pathlib import Path
from typing import List, Optional, Tuple

from backend.extractors.base import BaseExtractor
from backend.models.extraction import (
    ExtractedSection,
    ExtractedTable,
    ExtractionResult,
)

_ATX_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
_SETEXT_H1_RE = re.compile(r"^=+\s*$")
_SETEXT_H2_RE = re.compile(r"^-+\s*$")
_FENCE_RE = re.compile(r"^\s*(```|~~~)")
_TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)+\|?\s*$")


def _split_md_row(line: str) -> List[str]:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [cell.strip() for cell in stripped.split("|")]


class MarkdownExtractor(BaseExtractor):
    """Extracts structured Markdown preserving heading hierarchy and pipe tables."""

    name = "markdown_extractor"
    version = "1.0.0"
    supported_extensions = (".md",)

    def extract(self, file_path: Path) -> ExtractionResult:
        if not file_path.exists():
            return self._failed_result(file_path, f"File not found: '{file_path.name}'.")

        raw = file_path.read_bytes()
        if not raw:
            return ExtractionResult(
                source_filename=file_path.name,
                source_format=file_path.suffix.lower() or ".md",
                source_path=str(file_path),
                embedded_metadata={"size_bytes": 0, "line_count": 0, "heading_count": 0},
                extractor_name=self.name,
                extractor_version=self.version,
                status="empty",
                warnings=["Document is empty (0 bytes)."],
            )

        if b"\x00" in raw:
            return self._failed_result(
                file_path,
                "Binary NUL bytes detected in Markdown document.",
            )

        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            return self._failed_result(
                file_path,
                f"Invalid UTF-8 encoding in Markdown document: {exc}",
            )

        lines = text.splitlines()
        sections: List[ExtractedSection] = []
        tables: List[ExtractedTable] = []
        heading_stack: List[Tuple[int, str]] = []
        body_lines: List[str] = []
        body_start: Optional[int] = None
        in_fence = False
        heading_count = 0

        def _current_path() -> List[str]:
            return [h for _, h in heading_stack]

        def _push_heading(level: int, title: str, line_start: int, line_end: int) -> None:
            nonlocal heading_count
            heading_count += 1
            while heading_stack and heading_stack[-1][0] >= level:
                heading_stack.pop()
            heading_stack.append((level, title))
            sections.append(
                ExtractedSection(
                    order_index=len(sections),
                    heading=title,
                    heading_level=level,
                    heading_source="explicit",
                    section_path=_current_path(),
                    line_start=line_start,
                    line_end=line_end,
                    text=title,
                )
            )

        def _flush_body(end_line: int) -> None:
            nonlocal body_lines, body_start
            if not body_lines:
                return
            joined = "\n".join(body_lines).strip()
            if joined:
                sections.append(
                    ExtractedSection(
                        order_index=len(sections),
                        section_path=_current_path(),
                        line_start=body_start,
                        line_end=end_line,
                        text=joined,
                    )
                )
            body_lines = []
            body_start = None

        i = 0
        while i < len(lines):
            line = lines[i]
            line_no = i + 1

            # Track fenced code blocks so '#' comments aren't mistaken for headings.
            if _FENCE_RE.match(line):
                if body_start is None:
                    body_start = line_no
                body_lines.append(line)
                in_fence = not in_fence
                i += 1
                continue

            if in_fence:
                if body_start is None:
                    body_start = line_no
                body_lines.append(line)
                i += 1
                continue

            # ATX heading (# .. ######)
            atx_match = _ATX_RE.match(line)
            if atx_match:
                _flush_body(line_no - 1)
                level = len(atx_match.group(1))
                title = atx_match.group(2).strip()
                _push_heading(level, title, line_no, line_no)
                i += 1
                continue

            # Setext heading (title followed by === or ---)
            if (
                line.strip()
                and i + 1 < len(lines)
                and (_SETEXT_H1_RE.match(lines[i + 1]) or _SETEXT_H2_RE.match(lines[i + 1]))
            ):
                _flush_body(line_no - 1)
                level = 1 if _SETEXT_H1_RE.match(lines[i + 1]) else 2
                _push_heading(level, line.strip(), line_no, line_no + 1)
                i += 2
                continue

            # Markdown pipe table
            if (
                "|" in line
                and i + 1 < len(lines)
                and _TABLE_SEP_RE.match(lines[i + 1])
            ):
                _flush_body(line_no - 1)
                headers = _split_md_row(line)
                row_start = line_no
                table_rows: List[List[str]] = []
                j = i + 2
                while j < len(lines) and "|" in lines[j] and lines[j].strip():
                    table_rows.append(_split_md_row(lines[j]))
                    j += 1
                t_idx = len(tables)
                order_idx = len(sections)
                tables.append(
                    ExtractedTable(
                        table_index=t_idx,
                        section_path=_current_path(),
                        row_start=row_start,
                        row_end=j,
                        headers=headers,
                        rows=table_rows,
                        order_index=order_idx,
                    )
                )
                table_text = "\n".join(
                    [" | ".join(headers)] + [" | ".join(r) for r in table_rows]
                )
                sections.append(
                    ExtractedSection(
                        order_index=order_idx,
                        section_path=_current_path(),
                        line_start=row_start,
                        line_end=j,
                        text=table_text,
                        table_index=t_idx,
                    )
                )
                i = j
                continue

            if not line.strip():
                _flush_body(line_no - 1)
            else:
                if body_start is None:
                    body_start = line_no
                body_lines.append(line)
            i += 1

        _flush_body(len(lines))

        full_text = "\n\n".join(s.text for s in sections)
        status = "success" if full_text.strip() else "empty"
        warnings = ["No non-whitespace content found."] if status == "empty" else []

        title_meta = next((s.heading for s in sections if s.heading_level == 1), None)
        return ExtractionResult(
            source_filename=file_path.name,
            source_format=file_path.suffix.lower() or ".md",
            source_path=str(file_path),
            embedded_metadata={
                "encoding": "utf-8",
                "title": title_meta,
                "size_bytes": len(raw),
                "line_count": len(lines),
                "heading_count": heading_count,
                "table_count": len(tables),
            },
            sections=sections,
            tables=tables,
            full_text=full_text,
            warnings=warnings,
            extractor_name=self.name,
            extractor_version=self.version,
            status=status,
        )
