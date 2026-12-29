"""Unit tests for all six Week 02 format-specific extractors."""

from __future__ import annotations

import zipfile
from pathlib import Path

import pymupdf
import pytest
from docx import Document
from openpyxl import Workbook

from backend.extractors.base import check_ooxml_archive_safety
from backend.extractors.csv_extractor import CsvExtractor
from backend.extractors.docx_extractor import DocxExtractor
from backend.extractors.markdown_extractor import MarkdownExtractor
from backend.extractors.pdf_extractor import PdfExtractor
from backend.extractors.registry import (
    get_extractor_for_extension,
    get_supported_extractor_extensions,
)
from backend.extractors.txt_extractor import TxtExtractor
from backend.extractors.xlsx_extractor import XlsxExtractor


def test_registry_covers_all_six_supported_formats() -> None:
    assert get_supported_extractor_extensions() == (
        ".csv",
        ".docx",
        ".md",
        ".pdf",
        ".txt",
        ".xlsx",
    )
    with pytest.raises(ValueError, match="No extractor"):
        get_extractor_for_extension(".pptx")


def test_txt_extractor_paragraphs_empty_and_bad_encoding(tmp_path: Path) -> None:
    txt_file = tmp_path / "sample.txt"
    txt_file.write_text("First paragraph line 1.\nline 2.\n\nSecond paragraph.", encoding="utf-8")

    res = TxtExtractor().extract(txt_file)
    assert res.status == "success"
    assert len(res.sections) == 2
    assert res.sections[0].paragraph_index == 0
    assert (res.sections[0].line_start, res.sections[0].line_end) == (1, 2)
    assert res.sections[1].paragraph_index == 1
    assert (res.sections[1].line_start, res.sections[1].line_end) == (4, 4)
    assert res.embedded_metadata["paragraph_count"] == 2

    empty_file = tmp_path / "empty.txt"
    empty_file.write_bytes(b"")
    assert TxtExtractor().extract(empty_file).status == "empty"

    bad_utf8 = tmp_path / "bad.txt"
    bad_utf8.write_bytes(b"hello \xff\xfe world")
    assert TxtExtractor().extract(bad_utf8).status == "failed"

    nul_file = tmp_path / "nul.txt"
    nul_file.write_bytes(b"hello\x00world")
    assert TxtExtractor().extract(nul_file).status == "failed"


def test_markdown_extractor_atx_setext_fence_and_table(tmp_path: Path) -> None:
    md_file = tmp_path / "guide.md"
    md_file.write_text(
        "Title One\n"
        "=========\n\n"
        "Intro paragraph.\n\n"
        "## Sub Heading\n\n"
        "```python\n"
        "# Not a heading inside code fence\n"
        "x = 1\n"
        "```\n\n"
        "| Key | Value |\n"
        "| --- | ----- |\n"
        "| A   | 10    |\n"
        "| B   | 20    |\n",
        encoding="utf-8",
    )

    res = MarkdownExtractor().extract(md_file)
    assert res.status == "success"
    headings = [(s.heading_level, s.heading, s.heading_source) for s in res.sections if s.heading]
    assert headings == [
        (1, "Title One", "explicit"),
        (2, "Sub Heading", "explicit"),
    ]
    assert len(res.tables) == 1
    assert res.tables[0].headers == ["Key", "Value"]
    assert res.tables[0].rows == [["A", "10"], ["B", "20"]]
    assert res.tables[0].section_path == ["Title One", "Sub Heading"]
    assert res.embedded_metadata["title"] == "Title One"


def test_csv_extractor_headers_rows_and_cell_range(tmp_path: Path) -> None:
    csv_file = tmp_path / "data.csv"
    csv_file.write_text("id,name,role\n1,Alice,Analyst\n2,Bob,Lead\n", encoding="utf-8")

    res = CsvExtractor().extract(csv_file)
    assert res.status == "success"
    assert len(res.tables) == 1
    tbl = res.tables[0]
    assert tbl.headers == ["id", "name", "role"]
    assert tbl.rows == [["1", "Alice", "Analyst"], ["2", "Bob", "Lead"]]
    assert tbl.cell_range == "A1:C3"
    assert (tbl.row_start, tbl.row_end) == (1, 3)

    empty_csv = tmp_path / "empty.csv"
    empty_csv.write_bytes(b"")
    assert CsvExtractor().extract(empty_csv).status == "empty"


def test_docx_extractor_reading_order_headings_tables_and_metadata(tmp_path: Path) -> None:
    docx_file = tmp_path / "policy.docx"
    doc = Document()
    doc.core_properties.title = "Sample Policy"
    doc.core_properties.author = "QA Author"
    doc.add_heading("Section One", level=1)
    doc.add_paragraph("Before table paragraph.")
    tbl = doc.add_table(rows=2, cols=2)
    tbl.cell(0, 0).text = "Col1"
    tbl.cell(0, 1).text = "Col2"
    tbl.cell(1, 0).text = "Val1"
    tbl.cell(1, 1).text = "Val2"
    doc.add_heading("Subsection 1.1", level=2)
    doc.add_paragraph("After table paragraph.")
    doc.save(str(docx_file))

    res = DocxExtractor().extract(docx_file)
    assert res.status == "success"
    assert res.embedded_metadata["title"] == "Sample Policy"
    assert res.embedded_metadata["author"] == "QA Author"
    assert len(res.tables) == 1
    assert res.tables[0].headers == ["Col1", "Col2"]
    assert res.tables[0].rows == [["Val1", "Val2"]]

    # Verify exact reading order preserved: Heading -> Para -> Table -> Subheading -> Para
    order_texts = [s.text for s in res.sections]
    assert order_texts[0] == "Section One"
    assert order_texts[1] == "Before table paragraph."
    assert "Col1 | Col2" in order_texts[2]
    assert order_texts[3] == "Subsection 1.1"
    assert order_texts[4] == "After table paragraph."
    assert res.sections[4].section_path == ["Section One", "Subsection 1.1"]

    corrupt = tmp_path / "corrupt.docx"
    corrupt.write_bytes(b"not a zip archive")
    assert DocxExtractor().extract(corrupt).status == "failed"


def test_ooxml_archive_safety_rejects_traversal_member(tmp_path: Path) -> None:
    bad_zip = tmp_path / "traversal.docx"
    with zipfile.ZipFile(bad_zip, "w") as zf:
        zf.writestr("../evil.xml", "<x/>")
    with pytest.raises(ValueError, match="unsafe member path"):
        check_ooxml_archive_safety(bad_zip)


def test_xlsx_extractor_sheets_cell_ranges_and_no_formula_eval(tmp_path: Path) -> None:
    xlsx_file = tmp_path / "metrics.xlsx"
    wb = Workbook()
    wb.properties.title = "Metrics Workbook"
    wb.properties.creator = "QA"
    ws1 = wb.active
    ws1.title = "Summary"
    ws1.append(["Item", "Count"])
    ws1.append(["Docs", 5])
    ws1.append(["Total", "=SUM(B2:B2)"])  # Formula without cached value -> read as None/""
    ws2 = wb.create_sheet("Notes")
    ws2.append(["Note"])
    ws2.append(["Synthetic test sheet"])
    wb.save(str(xlsx_file))

    res = XlsxExtractor().extract(xlsx_file)
    assert res.status == "success"
    assert res.embedded_metadata["sheet_names"] == ["Summary", "Notes"]
    assert res.embedded_metadata["title"] == "Metrics Workbook"
    assert len(res.tables) == 2
    assert res.tables[0].sheet_name == "Summary"
    assert res.tables[0].cell_range == "A1:B3"
    # data_only=True must NOT execute formula strings
    assert res.tables[0].rows[1][1] == ""
    assert res.tables[1].sheet_name == "Notes"


def test_pdf_extractor_pages_outline_heuristic_and_corrupt(tmp_path: Path) -> None:
    pdf_file = tmp_path / "sample.pdf"
    doc = pymupdf.open()
    doc.set_metadata({"title": "Synthetic PDF", "author": "Unit Test"})
    p1 = doc.new_page()
    p1.insert_text((72, 72), "BIG DOCUMENT TITLE", fontsize=22)
    p1.insert_text((72, 120), "Normal body text on page one.", fontsize=11)
    p2 = doc.new_page()
    p2.insert_text((72, 72), "Normal body text on page two.", fontsize=11)
    doc.set_toc([[1, "Page One Outline", 1], [1, "Page Two Outline", 2]])
    doc.save(str(pdf_file))
    doc.close()

    res = PdfExtractor().extract(pdf_file)
    assert res.status == "success"
    assert res.page_count == 2
    assert res.embedded_metadata["title"] == "Synthetic PDF"
    pages_seen = {s.page_number for s in res.sections if s.page_number is not None}
    assert pages_seen == {1, 2}

    outline_headings = [s for s in res.sections if s.heading_source == "outline"]
    heuristic_headings = [s for s in res.sections if s.heading_source == "heuristic"]
    assert len(outline_headings) == 2
    assert len(heuristic_headings) >= 1
    assert any("heuristically" in w for w in res.warnings)

    corrupt = tmp_path / "corrupt.pdf"
    corrupt.write_bytes(b"NOT_A_PDF")
    assert PdfExtractor().extract(corrupt).status == "failed"

    empty_pdf = tmp_path / "empty.pdf"
    empty_pdf.write_bytes(b"")
    assert PdfExtractor().extract(empty_pdf).status == "empty"
