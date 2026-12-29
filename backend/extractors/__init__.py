"""Format-specific document extractors for Week 02."""

from backend.extractors.base import BaseExtractor, check_ooxml_archive_safety
from backend.extractors.registry import (
    get_extractor_for_extension,
    get_supported_extractor_extensions,
)

__all__ = [
    "BaseExtractor",
    "check_ooxml_archive_safety",
    "get_extractor_for_extension",
    "get_supported_extractor_extensions",
]
