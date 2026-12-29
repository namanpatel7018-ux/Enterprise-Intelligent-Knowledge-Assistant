"""PDF (.pdf) extractor using PyMuPDF preserving 1-indexed pages, TOC, and tables.

Heuristic font-size/bold heading detections are explicitly flagged with
`heading_source="heuristic"` so uncertain classifications are never presented
as guaranteed structure.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pymupdf

from backend.extractors.base import BaseExtractor
from backend.models.extraction import (
    ExtractedSection,
    ExtractedTable,
    ExtractionResult,
)


def _median_body_font_size(doc: pymupdf.Document, max_sample_pages: int = 10) -> float:
    """Estimate median body font size from text spans across initial pages."""
    sizes: Counter[float] = Counter()
    for page_idx in range(min(len(doc), max_sample_pages)):
        page = doc[page_idx]
        text_dict = page.get_text("dict")
        for block in text_dict.get("blocks", []):
            if block.get("type") != 0:
                continue
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    txt = span.get("text", "").strip()
                    size = round(float(span.get("size", 0.0)), 1)
                    if txt and size > 0:
                        sizes[size] += len(txt)
    if not sizes:
        return 11.0
    return sizes.most_common(1)[0][0]


class PdfExtractor(BaseExtractor):
    """Extracts 1-indexed page text, outline/heuristic headings, tables, and metadata."""

    name = "pdf_extractor"
    version = "1.0.0"
    supported_extensions = (".pdf",)

    def extract(self, file_path: Path) -> ExtractionResult:
        if not file_path.exists():
            return self._failed_result(file_path, f"File not found: '{file_path.name}'.")

        raw_size = file_path.stat().st_size
        if raw_size == 0:
            return ExtractionResult(
                source_filename=file_path.name,
                source_format=file_path.suffix.lower() or ".pdf",
                source_path=str(file_path),
                page_count=0,
                embedded_metadata={"size_bytes": 0},
                extractor_name=self.name,
                extractor_version=self.version,
                status="empty",
                warnings=["PDF document is empty (0 bytes)."],
            )

        with file_path.open("rb") as fh:
            header = fh.read(5)
        if header != b"%PDF-":
            return self._failed_result(
                file_path,
                "File does not start with valid PDF header signature ('%PDF-').",
            )

        try:
            doc = pymupdf.open(str(file_path))
        except Exception as exc:
            return self._failed_result(file_path, f"Failed to open PDF document: {exc}")

        try:
            if doc.is_encrypted:
                return self._failed_result(
                    file_path,
                    "PDF document is encrypted / password-protected and cannot be extracted.",
                )

            page_count = len(doc)
            if page_count == 0:
                return ExtractionResult(
                    source_filename=file_path.name,
                    source_format=".pdf",
                    source_path=str(file_path),
                    page_count=0,
                    embedded_metadata={"size_bytes": raw_size},
                    extractor_name=self.name,
                    extractor_version=self.version,
                    status="empty",
                    warnings=["PDF contains 0 pages."],
                )

            # Collect TOC outline entries keyed by 1-indexed page number.
            toc_by_page: Dict[int, List[Tuple[int, str]]] = {}
            for entry in doc.get_toc(simple=True) or []:
                if len(entry) >= 3:
                    lvl = max(1, min(6, int(entry[0])))
                    title = str(entry[1]).strip()
                    p_num = int(entry[2])
                    if title and p_num >= 1:
                        toc_by_page.setdefault(p_num, []).append((lvl, title))

            body_size = _median_body_font_size(doc)
            sections: List[ExtractedSection] = []
            tables: List[ExtractedTable] = []
            warnings: List[str] = []
            heading_stack: List[Tuple[int, str]] = []
            empty_pages = 0
            heuristic_headings_used = 0

            def _current_path() -> List[str]:
                return [h for _, h in heading_stack]

            def _push_heading(lvl: int, title: str) -> None:
                while heading_stack and heading_stack[-1][0] >= lvl:
                    heading_stack.pop()
                heading_stack.append((lvl, title))

            for page_idx in range(page_count):
                page_num = page_idx + 1  # Strictly 1-indexed
                page = doc[page_idx]

                # Emit outline headings attached to this page first.
                for lvl, title in toc_by_page.get(page_num, []):
                    _push_heading(lvl, title)
                    sections.append(
                        ExtractedSection(
                            order_index=len(sections),
                            heading=title,
                            heading_level=lvl,
                            heading_source="outline",
                            section_path=_current_path(),
                            page_number=page_num,
                            text=title,
                        )
                    )

                # Extract text blocks in reading order with flagged heuristic heading check.
                text_dict = page.get_text("dict")
                page_has_text = False
                for block in text_dict.get("blocks", []):
                    if block.get("type") != 0:
                        continue
                    lines_text: List[str] = []
                    max_size = 0.0
                    all_bold = True
                    has_spans = False
                    for line in block.get("lines", []):
                        line_str = "".join(s.get("text", "") for s in line.get("spans", [])).strip()
                        if line_str:
                            lines_text.append(line_str)
                        for span in line.get("spans", []):
                            stxt = span.get("text", "").strip()
                            if stxt:
                                has_spans = True
                                max_size = max(max_size, float(span.get("size", 0.0)))
                                flags = int(span.get("flags", 0))
                                if not (flags & 16):  # PyMuPDF bold flag bit
                                    all_bold = False

                    block_text = "\n".join(lines_text).strip()
                    if not block_text:
                        continue
                    page_has_text = True

                    is_heuristic_heading = (
                        has_spans
                        and len(block_text) <= 140
                        and len(lines_text) <= 2
                        and (
                            max_size >= body_size * 1.25
                            or (all_bold and max_size >= body_size * 1.05)
                        )
                    )
                    if is_heuristic_heading:
                        lvl = 1 if max_size >= body_size * 1.6 else (2 if max_size >= body_size * 1.3 else 3)
                        heuristic_headings_used += 1
                        _push_heading(lvl, block_text)
                        sections.append(
                            ExtractedSection(
                                order_index=len(sections),
                                heading=block_text,
                                heading_level=lvl,
                                heading_source="heuristic",
                                section_path=_current_path(),
                                page_number=page_num,
                                text=block_text,
                            )
                        )
                    else:
                        sections.append(
                            ExtractedSection(
                                order_index=len(sections),
                                section_path=_current_path(),
                                page_number=page_num,
                                text=block_text,
                            )
                        )

                # Optional structured table extraction via PyMuPDF
                try:
                    finder = page.find_tables()
                    found_tables = list(finder.tables) if finder else []
                except Exception:
                    found_tables = []

                for tbl in found_tables:
                    try:
                        extracted_rows = tbl.extract() or []
                    except Exception:
                        continue
                    cleaned_rows = [
                        ["" if c is None else str(c).strip().replace("\n", " ") for c in row]
                        for row in extracted_rows
                    ]
                    if not cleaned_rows or all(not any(c for c in r) for r in cleaned_rows):
                        continue
                    t_idx = len(tables)
                    tables.append(
                        ExtractedTable(
                            table_index=t_idx,
                            page_number=page_num,
                            section_path=_current_path(),
                            row_start=1,
                            row_end=len(cleaned_rows),
                            headers=cleaned_rows[0],
                            rows=cleaned_rows[1:],
                            order_index=len(sections),
                        )
                    )

                if not page_has_text:
                    empty_pages += 1

            if heuristic_headings_used > 0:
                warnings.append(
                    f"{heuristic_headings_used} heading(s) were detected heuristically from font "
                    "size/weight and are flagged heading_source='heuristic'."
                )
            if empty_pages > 0:
                warnings.append(
                    f"{empty_pages} of {page_count} page(s) contained no embedded text layer."
                )

            raw_meta = {k: v for k, v in (doc.metadata or {}).items() if v}
            raw_meta["size_bytes"] = raw_size
            raw_meta["page_count"] = page_count
            raw_meta["empty_text_pages"] = empty_pages
            raw_meta["toc_entry_count"] = sum(len(v) for v in toc_by_page.values())
            raw_meta["table_count"] = len(tables)
            raw_meta["estimated_body_font_size"] = body_size

            full_text = "\n\n".join(s.text for s in sections)
            if not full_text.strip():
                status = "empty"
            elif empty_pages > 0:
                status = "partial"
            else:
                status = "success"

            return ExtractionResult(
                source_filename=file_path.name,
                source_format=".pdf",
                source_path=str(file_path),
                page_count=page_count,
                embedded_metadata=raw_meta,
                sections=sections,
                tables=tables,
                full_text=full_text,
                warnings=warnings,
                extractor_name=self.name,
                extractor_version=self.version,
                status=status,
            )
        finally:
            doc.close()
