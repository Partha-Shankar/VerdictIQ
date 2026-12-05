"""
PyMuPDF (fitz) PDF text extraction service.
Validates file size (settings.max_upload_size_bytes, 20 MB by default) and that the file is a readable PDF.
"""

from __future__ import annotations

from typing import Any

import fitz  # PyMuPDF
from pydantic import BaseModel

from app.core.config import settings
from app.core.logging import get_logger
from app.services.storage.exceptions import InvalidPdfError, PdfTooLargeError

logger = get_logger(__name__)

# One limit for the app, the settings and the parser (they used to disagree: 20 MB promised, 10 MB enforced).
MAX_FILE_SIZE_BYTES = settings.max_upload_size_bytes


class PdfExtractionResult(BaseModel):
    """Extracted text result container from PyMuPDF."""

    extracted_text: str
    page_count: int
    file_size_bytes: int
    metadata: dict[str, Any] = {}


class PdfParserService:
    """Production service for extracting text from PDF petition documents."""

    def __init__(self, max_file_size: int = MAX_FILE_SIZE_BYTES) -> None:
        self.max_file_size = max_file_size

    def extract_text_from_bytes(
        self,
        file_bytes: bytes,
        filename: str = "document.pdf",
    ) -> PdfExtractionResult:
        """Validate and extract text from raw PDF bytes using PyMuPDF (fitz)."""
        file_size = len(file_bytes)
        if file_size > self.max_file_size:
            msg = f"The PDF is larger than {self.max_file_size // (1024 * 1024)} MB. Please upload a smaller file."
            logger.warning(msg, filename=filename)
            raise PdfTooLargeError(msg)

        if not file_bytes:
            msg = "Uploaded PDF file is empty (0 bytes)"
            raise InvalidPdfError(msg)

        try:
            doc = fitz.open(stream=file_bytes, filetype="pdf")
            page_count = len(doc)

            if page_count == 0:
                msg = "PDF document contains 0 pages"
                raise InvalidPdfError(msg)

            pages_text: list[str] = []
            for page_num in range(page_count):
                page = doc.load_page(page_num)
                text = page.get_text()
                if text and text.strip():
                    pages_text.append(text.strip())

            full_text = "\n\n".join(pages_text)

            pdf_meta = {
                "format": doc.metadata.get("format", "PDF"),
                "title": doc.metadata.get("title", ""),
                "author": doc.metadata.get("author", ""),
            }

            doc.close()

            if not full_text.strip():
                logger.warning("PDF document extracted text is empty", filename=filename)

            logger.info(
                "PDF text extraction complete",
                filename=filename,
                page_count=page_count,
                extracted_length=len(full_text),
            )

            return PdfExtractionResult(
                extracted_text=full_text,
                page_count=page_count,
                file_size_bytes=file_size,
                metadata=pdf_meta,
            )

        except Exception as exc:
            if isinstance(exc, (PdfTooLargeError, InvalidPdfError)):
                raise
            logger.error("Failed to parse PDF using PyMuPDF", filename=filename, error=str(exc))
            msg = f"Failed to parse PDF document: {exc!s}"
            raise InvalidPdfError(msg, raw_error=exc) from exc
