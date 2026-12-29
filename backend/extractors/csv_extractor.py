"""CSV (.csv) extractor preserving headers, row numbers, and cell ranges."""

from __future__ import annotations

import csv
import io
from pathlib import Path
from typing import List

from backend.extractors.base import BaseExtractor
from backend.models.extraction import (
    ExtractedSection,
    ExtractedTable,
    ExtractionResult,
)


def _col_letter(col_idx_1based: int) -> str:
    """Convert 1-based column index to Excel-style column letter (1->A, 27->AA)."""
    result = ""
    n = col_idx_1based
    while n > 0:
        n, rem = divmod(n - 1, 26)
        result = chr(65 + rem) + result
    return result or "A"


class CsvExtractor(BaseExtractor):
    """Extracts tabular data from UTF-8 CSV files with row and cell references."""

    name = "csv_extractor"
    version = "1.0.0"
    supported_extensions = (".csv",)

    def extract(self, file_path: Path) -> ExtractionResult:
        if not file_path.exists():
            return self._failed_result(file_path, f"File not found: '{file_path.name}'.")

        raw = file_path.read_bytes()
        if not raw:
            return ExtractionResult(
                source_filename=file_path.name,
                source_format=file_path.suffix.lower() or ".csv",
                source_path=str(file_path),
                embedded_metadata={"size_bytes": 0, "row_count": 0, "column_count": 0},
                extractor_name=self.name,
                extractor_version=self.version,
                status="empty",
                warnings=["CSV document is empty (0 bytes)."],
            )

        if b"\x00" in raw:
            return self._failed_result(
                file_path,
                "Binary NUL bytes detected in CSV document.",
            )

        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            return self._failed_result(
                file_path,
                f"Invalid UTF-8 encoding in CSV document: {exc}",
            )

        try:
            reader = csv.reader(io.StringIO(text, newline=""))
            all_rows: List[List[str]] = [row for row in reader]
        except csv.Error as exc:
            return self._failed_result(file_path, f"Malformed CSV content: {exc}")

        if not all_rows or all(not any(c.strip() for c in r) for r in all_rows):
            return ExtractionResult(
                source_filename=file_path.name,
                source_format=file_path.suffix.lower() or ".csv",
                source_path=str(file_path),
                embedded_metadata={"size_bytes": len(raw), "row_count": 0, "column_count": 0},
                extractor_name=self.name,
                extractor_version=self.version,
                status="empty",
                warnings=["CSV contains no non-empty rows."],
            )

        headers = all_rows[0]
        data_rows = all_rows[1:]
        col_count = max(len(r) for r in all_rows)
        total_rows = len(all_rows)
        cell_range = f"A1:{_col_letter(col_count)}{total_rows}"

        table = ExtractedTable(
            table_index=0,
            row_start=1,
            row_end=total_rows,
            cell_range=cell_range,
            headers=headers,
            rows=data_rows,
            order_index=0,
        )

        lines = [" | ".join(headers)] + [" | ".join(r) for r in data_rows]
        full_text = "\n".join(lines)
        section = ExtractedSection(
            order_index=0,
            line_start=1,
            line_end=total_rows,
            cell_range=cell_range,
            text=full_text,
            table_index=0,
        )

        return ExtractionResult(
            source_filename=file_path.name,
            source_format=file_path.suffix.lower() or ".csv",
            source_path=str(file_path),
            embedded_metadata={
                "encoding": "utf-8",
                "size_bytes": len(raw),
                "row_count": total_rows,
                "data_row_count": len(data_rows),
                "column_count": col_count,
                "cell_range": cell_range,
            },
            sections=[section],
            tables=[table],
            full_text=full_text,
            extractor_name=self.name,
            extractor_version=self.version,
            status="success",
        )
