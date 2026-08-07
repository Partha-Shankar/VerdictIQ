"""
Document Storage & PDF Parsing Service package.
"""

from app.services.storage.exceptions import (
    InvalidPdfError,
    PdfTooLargeError,
    StorageException,
    StorageNotFoundError,
    StorageUploadError,
)
from app.services.storage.pdf_parser import PdfExtractionResult, PdfParserService
from app.services.storage.r2_storage import StorageService


def get_storage_service() -> StorageService:
    """FastAPI dependency yielding StorageService instance."""
    return StorageService()


def get_pdf_parser_service() -> PdfParserService:
    """FastAPI dependency yielding PdfParserService instance."""
    return PdfParserService()


__all__ = [
    "InvalidPdfError",
    "PdfExtractionResult",
    "PdfParserService",
    "PdfTooLargeError",
    "StorageException",
    "StorageNotFoundError",
    "StorageService",
    "StorageUploadError",
    "get_pdf_parser_service",
    "get_storage_service",
]
