"""DOCX (.docx) extractor preserving reading order, heading styles, tables, and metadata."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Iterator, List, Tuple, Union

from docx import Document
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import Table
from docx.text.paragraph import Paragraph

from backend.extractors.base import BaseExtractor, check_ooxml_archive_safety
from backend.models.extraction import (
    ExtractedSection,
    ExtractedTable,
    ExtractionResult,
)

_HEADING_STYLE_RE = re.compile(r"^Heading\s+([1-6])$", re.IGNORECASE)


def _iter_block_items(doc: Document) -> Iterator[Union[Paragraph, Table]]:
    """Yield paragraphs and tables in exact OOXML body reading order."""
    parent_elm = doc.element.body
    for child in parent_elm.iterchildren():
        if isinstance(child, CT_P):
            yield Paragraph(child, doc)
        elif isinstance(child, CT_Tbl):
            yield Table(child, doc)


def _heading_level(paragraph: Paragraph) -> int | None:
    """Return heading level 1..6 when paragraph uses a standard Heading/Title style."""
    style_name = (paragraph.style.name if paragraph.style else "") or ""
    if style_name.strip().lower() == "title":
        return 1
    match = _HEADING_STYLE_RE.match(style_name.strip())
    if match:
        return int(match.group(1))
    return None


class DocxExtractor(BaseExtractor):
    """Extracts structured content from DOCX preserving paragraph/table order."""

    name = "docx_extractor"
    version = "1.0.0"
    supported_extensions = (".docx",)

    def extract(self, file_path: Path) -> ExtractionResult:
        if not file_path.exists():
            return self._failed_result(file_path, f"File not found: '{file_path.name}'.")

        if file_path.stat().st_size == 0:
            return ExtractionResult(
                source_filename=file_path.name,
                source_format=file_path.suffix.lower() or ".docx",
                source_path=str(file_path),
                embedded_metadata={"size_bytes": 0},
                extractor_name=self.name,
                extractor_version=self.version,
                status="empty",
                warnings=["DOCX document is empty (0 bytes)."],
            )

        try:
            check_ooxml_archive_safety(file_path)
            doc = Document(str(file_path))
        except Exception as exc:
            return self._failed_result(
                file_path,
                f"Failed to safely open DOCX document: {exc}",
            )

        sections: List[ExtractedSection] = []
        tables: List[ExtractedTable] = []
        heading_stack: List[Tuple[int, str]] = []
        para_idx = 0
        warnings: List[str] = []

        def _current_path() -> List[str]:
            return [h for _, h in heading_stack]

        for block in _iter_block_items(doc):
            if isinstance(block, Paragraph):
                text = block.text.strip()
                if not text:
                    continue
                lvl = _heading_level(block)
                if lvl is not None:
                    while heading_stack and heading_stack[-1][0] >= lvl:
                        heading_stack.pop()
                    heading_stack.append((lvl, text))
                    sections.append(
                        ExtractedSection(
                            order_index=len(sections),
                            heading=text,
                            heading_level=lvl,
                            heading_source="explicit",
                            section_path=_current_path(),
                            paragraph_index=para_idx,
                            text=text,
                        )
                    )
                else:
                    sections.append(
                        ExtractedSection(
                            order_index=len(sections),
                            section_path=_current_path(),
                            paragraph_index=para_idx,
                            text=text,
                        )
                    )
                para_idx += 1
            elif isinstance(block, Table):
                raw_rows = [
                    [cell.text.strip().replace("\n", " ") for cell in row.cells]
                    for row in block.rows
                ]
                if not raw_rows:
                    continue
                headers = raw_rows[0]
                data_rows = raw_rows[1:]
                t_idx = len(tables)
                order_idx = len(sections)
                tables.append(
                    ExtractedTable(
                        table_index=t_idx,
                        section_path=_current_path(),
                        row_start=1,
                        row_end=len(raw_rows),
                        headers=headers,
                        rows=data_rows,
                        order_index=order_idx,
                    )
                )
                table_text = "\n".join(
                    [" | ".join(headers)] + [" | ".join(r) for r in data_rows]
                )
                sections.append(
                    ExtractedSection(
                        order_index=order_idx,
                        section_path=_current_path(),
                        text=table_text,
                        table_index=t_idx,
                    )
                )

        props = doc.core_properties
        embedded_metadata = {
            "title": props.title or None,
            "author": props.author or None,
            "subject": props.subject or None,
            "keywords": props.keywords or None,
            "category": props.category or None,
            "created": props.created.isoformat() if props.created else None,
            "modified": props.modified.isoformat() if props.modified else None,
            "paragraph_count": para_idx,
            "table_count": len(tables),
            "size_bytes": file_path.stat().st_size,
        }

        full_text = "\n\n".join(s.text for s in sections)
        status = "success" if full_text.strip() else "empty"
        if status == "empty":
            warnings.append("DOCX document contains no extractable text or tables.")

        return ExtractionResult(
            source_filename=file_path.name,
            source_format=file_path.suffix.lower() or ".docx",
            source_path=str(file_path),
            embedded_metadata=embedded_metadata,
            sections=sections,
            tables=tables,
            full_text=full_text,
            warnings=warnings,
            extractor_name=self.name,
            extractor_version=self.version,
            status=status,
        )
