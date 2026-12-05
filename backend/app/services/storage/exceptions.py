"""
Exceptions for Document Storage & PDF Parsing Service.
"""

from __future__ import annotations

from typing import Any


class StorageException(Exception):
    """Base exception for all document storage and PDF parsing errors."""

    def __init__(
        self,
        message: str,
        raw_error: Exception | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.raw_error = raw_error
        self.details = details or {}

    def __str__(self) -> str:
        return f"[StorageError] {self.message}"


class StorageUploadError(StorageException):
    """Raised when uploading a file object to Cloudflare R2 fails."""


class StorageNotFoundError(StorageException):
    """Raised when a requested storage key is not found in R2."""


class InvalidPdfError(StorageException):
    """Raised when a file is not a valid PDF or is corrupted."""


class PdfTooLargeError(StorageException):
    """Raised when a PDF file is larger than the upload limit (settings.max_upload_size_bytes)."""
