"""Structured Pydantic models for Week 02 document extraction output."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


def _utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class ExtractedTable(BaseModel):
    """Structured representation of a table extracted from a document."""

    model_config = ConfigDict(str_strip_whitespace=False)

    table_index: int = Field(..., ge=0)
    page_number: Optional[int] = Field(default=None, ge=1)
    section_path: List[str] = Field(default_factory=list)
    sheet_name: Optional[str] = None
    cell_range: Optional[str] = None
    row_start: Optional[int] = Field(default=None, ge=1)
    row_end: Optional[int] = Field(default=None, ge=1)
    headers: List[str] = Field(default_factory=list)
    rows: List[List[str]] = Field(default_factory=list)
    order_index: Optional[int] = Field(default=None, ge=0)


class ExtractedSection(BaseModel):
    """Ordered text or heading block preserving source location references."""

    model_config = ConfigDict(str_strip_whitespace=False)

    order_index: int = Field(..., ge=0)
    heading: Optional[str] = None
    heading_level: Optional[int] = Field(default=None, ge=1, le=6)
    heading_source: Optional[Literal["explicit", "outline", "heuristic"]] = None
    section_path: List[str] = Field(default_factory=list)
    page_number: Optional[int] = Field(default=None, ge=1)
    paragraph_index: Optional[int] = Field(default=None, ge=0)
    line_start: Optional[int] = Field(default=None, ge=1)
    line_end: Optional[int] = Field(default=None, ge=1)
    sheet_name: Optional[str] = None
    cell_range: Optional[str] = None
    text: str = ""
    table_index: Optional[int] = Field(default=None, ge=0)


class ExtractionResult(BaseModel):
    """Common structured extraction output across all Week 02 supported formats."""

    model_config = ConfigDict(str_strip_whitespace=False)

    source_filename: str
    source_format: str
    source_path: Optional[str] = None
    document_uid: Optional[str] = None
    access_scope: Optional[str] = None
    is_sample: bool = False
    page_count: Optional[int] = Field(default=None, ge=0)
    # Separated metadata dictionaries so neither overwrites the other.
    embedded_metadata: Dict[str, Any] = Field(default_factory=dict)
    governance_metadata: Dict[str, Any] = Field(default_factory=dict)
    sections: List[ExtractedSection] = Field(default_factory=list)
    tables: List[ExtractedTable] = Field(default_factory=list)
    full_text: str = ""
    warnings: List[str] = Field(default_factory=list)
    error_message: Optional[str] = None
    extractor_name: str
    extractor_version: str = "1.0.0"
    extracted_at: str = Field(default_factory=_utc_now_iso)
    status: Literal["success", "partial", "empty", "failed"] = "success"
