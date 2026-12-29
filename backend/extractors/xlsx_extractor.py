"""XLSX (.xlsx) extractor using openpyxl in read-only, data-only mode (no formula eval)."""

from __future__ import annotations

from pathlib import Path
from typing import List

from openpyxl import load_workbook

from backend.extractors.base import BaseExtractor, check_ooxml_archive_safety
from backend.models.extraction import (
    ExtractedSection,
    ExtractedTable,
    ExtractionResult,
)


def _col_letter(col_idx_1based: int) -> str:
    result = ""
    n = col_idx_1based
    while n > 0:
        n, rem = divmod(n - 1, 26)
        result = chr(65 + rem) + result
    return result or "A"


class XlsxExtractor(BaseExtractor):
    """Extracts sheet names, headers, rows, cell ranges, and metadata safely."""

    name = "xlsx_extractor"
    version = "1.0.0"
    supported_extensions = (".xlsx",)

    def extract(self, file_path: Path) -> ExtractionResult:
        if not file_path.exists():
            return self._failed_result(file_path, f"File not found: '{file_path.name}'.")

        if file_path.stat().st_size == 0:
            return ExtractionResult(
                source_filename=file_path.name,
                source_format=file_path.suffix.lower() or ".xlsx",
                source_path=str(file_path),
                embedded_metadata={"size_bytes": 0, "sheet_count": 0},
                extractor_name=self.name,
                extractor_version=self.version,
                status="empty",
                warnings=["XLSX workbook is empty (0 bytes)."],
            )

        try:
            check_ooxml_archive_safety(file_path)
            wb = load_workbook(filename=str(file_path), read_only=True, data_only=True)
        except Exception as exc:
            return self._failed_result(
                file_path,
                f"Failed to safely open XLSX workbook: {exc}",
            )

        sections: List[ExtractedSection] = []
        tables: List[ExtractedTable] = []
        warnings: List[str] = []

        try:
            sheet_names = list(wb.sheetnames)
            for sheet_name in sheet_names:
                ws = wb[sheet_name]
                rows: List[List[str]] = []
                for row in ws.iter_rows(values_only=True):
                    str_row = ["" if cell is None else str(cell) for cell in row]
                    if any(cell.strip() for cell in str_row):
                        rows.append(str_row)

                # Always record sheet heading as top-level section reference.
                sections.append(
                    ExtractedSection(
                        order_index=len(sections),
                        heading=sheet_name,
                        heading_level=1,
                        heading_source="explicit",
                        section_path=[sheet_name],
                        sheet_name=sheet_name,
                        text=sheet_name,
                    )
                )

                if not rows:
                    warnings.append(f"Sheet '{sheet_name}' contains no non-empty rows.")
                    continue

                max_cols = max(len(r) for r in rows)
                row_count = len(rows)
                cell_range = f"A1:{_col_letter(max_cols)}{row_count}"
                headers = rows[0]
                data_rows = rows[1:]
                t_idx = len(tables)
                order_idx = len(sections)

                tables.append(
                    ExtractedTable(
                        table_index=t_idx,
                        section_path=[sheet_name],
                        sheet_name=sheet_name,
                        cell_range=cell_range,
                        row_start=1,
                        row_end=row_count,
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
                        section_path=[sheet_name],
                        sheet_name=sheet_name,
                        cell_range=cell_range,
                        text=table_text,
                        table_index=t_idx,
                    )
                )

            props = wb.properties
            embedded_metadata = {
                "title": props.title or None,
                "creator": props.creator or None,
                "subject": props.subject or None,
                "created": props.created.isoformat() if props.created else None,
                "modified": props.modified.isoformat() if props.modified else None,
                "sheet_names": sheet_names,
                "sheet_count": len(sheet_names),
                "table_count": len(tables),
                "size_bytes": file_path.stat().st_size,
            }
        finally:
            wb.close()

        full_text = "\n\n".join(s.text for s in sections)
        status = "success" if tables else ("empty" if not full_text.strip() else "partial")

        return ExtractionResult(
            source_filename=file_path.name,
            source_format=file_path.suffix.lower() or ".xlsx",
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
