"""Smoke tests verifying clean module imports without circular import errors."""

from __future__ import annotations

import importlib

MODULES_TO_IMPORT = [
    "config",
    "config.settings",
    "backend",
    "backend.database",
    "backend.database.connection",
    "backend.database.initialization",
    "backend.models",
    "backend.models.document",
    "backend.models.question",
    "backend.models.extraction",
    "backend.extractors",
    "backend.extractors.base",
    "backend.extractors.registry",
    "backend.extractors.txt_extractor",
    "backend.extractors.markdown_extractor",
    "backend.extractors.csv_extractor",
    "backend.extractors.docx_extractor",
    "backend.extractors.xlsx_extractor",
    "backend.extractors.pdf_extractor",
    "backend.services.extraction_service",
    "backend.repositories",
    "backend.repositories.document_repository",
    "backend.repositories.question_repository",
    "backend.validators",
    "backend.validators.document_validator",
    "backend.services",
    "backend.services.format_validator",
    "backend.services.file_storage_service",
    "backend.services.access_control_service",
    "backend.services.document_service",
    "backend.services.question_service",
    "backend.services.verification_service",
    "frontend",
    "frontend.components",
    "frontend.components.header",
    "frontend.components.metrics",
    "frontend.components.sidebar",
    "frontend.views",
    "frontend.views.dashboard",
    "frontend.views.document_inventory",
    "frontend.views.access_boundaries",
    "frontend.views.question_set",
    "frontend.views.verification",
    "app",
]


def test_all_modules_import_cleanly() -> None:
    for module_name in MODULES_TO_IMPORT:
        module = importlib.import_module(module_name)
        assert module is not None


def test_navigation_registry_matches_sidebar() -> None:
    from app import VIEW_REGISTRY
    from frontend.components.sidebar import NAVIGATION_ITEMS

    assert set(NAVIGATION_ITEMS) == set(VIEW_REGISTRY.keys())
    assert len(NAVIGATION_ITEMS) == 5
