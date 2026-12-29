"""Registry mapping supported file extensions to format-specific extractors."""

from __future__ import annotations

from typing import Dict, Type

from backend.extractors.base import BaseExtractor
from backend.extractors.csv_extractor import CsvExtractor
from backend.extractors.docx_extractor import DocxExtractor
from backend.extractors.markdown_extractor import MarkdownExtractor
from backend.extractors.pdf_extractor import PdfExtractor
from backend.extractors.txt_extractor import TxtExtractor
from backend.extractors.xlsx_extractor import XlsxExtractor

_EXTRACTOR_CLASSES: Dict[str, Type[BaseExtractor]] = {
    ".pdf": PdfExtractor,
    ".docx": DocxExtractor,
    ".txt": TxtExtractor,
    ".md": MarkdownExtractor,
    ".csv": CsvExtractor,
    ".xlsx": XlsxExtractor,
}


def get_extractor_for_extension(extension: str) -> BaseExtractor:
    """Return an instantiated extractor for a normalized dot-prefixed extension."""
    ext = extension.strip().lower()
    if ext and not ext.startswith("."):
        ext = f".{ext}"
    extractor_cls = _EXTRACTOR_CLASSES.get(ext)
    if extractor_cls is None:
        supported = ", ".join(sorted(_EXTRACTOR_CLASSES.keys()))
        raise ValueError(
            f"No extractor registered for extension '{extension}'. Supported: {supported}."
        )
    return extractor_cls()


def get_supported_extractor_extensions() -> tuple[str, ...]:
    """Return sorted tuple of extensions supported by registered extractors."""
    return tuple(sorted(_EXTRACTOR_CLASSES.keys()))
