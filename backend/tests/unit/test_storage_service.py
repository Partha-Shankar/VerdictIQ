"""
Unit tests for StorageService (Cloudflare R2) and PdfParserService (PyMuPDF).
"""

from __future__ import annotations

import fitz  # PyMuPDF
import pytest
from app.services.storage.exceptions import InvalidPdfError, PdfTooLargeError
from app.services.storage.pdf_parser import PdfParserService
from app.services.storage.r2_storage import StorageService


def create_sample_pdf_bytes(text: str = "Sample Petition text for legal testing.") -> bytes:
    """Helper to generate valid sample PDF bytes using PyMuPDF."""
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 50), text)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def test_pdf_parser_valid_text_extraction() -> None:
    parser = PdfParserService()
    sample_bytes = create_sample_pdf_bytes("Supreme Court of India Petition Text")

    result = parser.extract_text_from_bytes(sample_bytes, filename="petition.pdf")
    assert result.page_count == 1
    assert "Supreme Court of India Petition Text" in result.extracted_text
    assert result.file_size_bytes == len(sample_bytes)


def test_pdf_parser_empty_file_raises_error() -> None:
    parser = PdfParserService()
    with pytest.raises(InvalidPdfError) as exc_info:
        parser.extract_text_from_bytes(b"", filename="empty.pdf")
    assert "Uploaded PDF file is empty" in exc_info.value.message


def test_pdf_parser_oversized_file_raises_error() -> None:
    parser = PdfParserService(max_file_size=100)  # 100 bytes limit
    large_bytes = create_sample_pdf_bytes("A" * 500)

    with pytest.raises(PdfTooLargeError) as exc_info:
        parser.extract_text_from_bytes(large_bytes, filename="large.pdf")
    assert "exceeds maximum limit" in exc_info.value.message


def test_r2_storage_service_initialization() -> None:
    storage = StorageService(
        account_id="b34d0c60e9989b238103fdd066b91e4e",
        bucket_name="lawassist",
    )
    assert storage.account_id == "b34d0c60e9989b238103fdd066b91e4e"
    assert storage.bucket_name == "lawassist"
    assert storage.endpoint_url == "https://b34d0c60e9989b238103fdd066b91e4e.r2.cloudflarestorage.com"
