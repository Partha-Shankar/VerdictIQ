"""PDF uploads fail with a clear 4xx (never a 500), and a server error never leaks exception text."""

from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import settings
from app.main import create_app
from app.services.storage.pdf_parser import PdfParserService


def test_parser_limit_matches_the_upload_limit() -> None:
    # The app and the settings promise 20 MB; the parser used to enforce 10 MB.
    assert PdfParserService().max_file_size == settings.max_upload_size_bytes == 20 * 1024 * 1024


@pytest.mark.asyncio
async def test_unreadable_pdf_is_a_422(client: AsyncClient, auth_headers: dict) -> None:
    files = {"file": ("broken.pdf", b"this is not a pdf", "application/pdf")}
    for path in ("/api/verify/upload", "/api/research/upload"):
        res = await client.post(path, files=files, headers=auth_headers)
        assert res.status_code == 422, path
        assert res.json()["code"] == "INVALID_PDF"


@pytest.mark.asyncio
async def test_oversized_pdf_is_a_413(client: AsyncClient, auth_headers: dict) -> None:
    big = b"%PDF-1.4\n" + b"0" * settings.max_upload_size_bytes
    res = await client.post("/api/verify/upload", files={"file": ("big.pdf", big, "application/pdf")}, headers=auth_headers)
    assert res.status_code == 413
    assert res.json()["code"] == "PDF_TOO_LARGE"
    assert "20 MB" in res.json()["message"]


@pytest.mark.asyncio
async def test_unhandled_error_does_not_leak_its_text() -> None:
    app = create_app()

    @app.get("/boom")
    async def boom() -> None:
        raise RuntimeError("postgresql://user:secret@db.internal/prod")

    async with AsyncClient(transport=ASGITransport(app=app, raise_app_exceptions=False), base_url="http://test") as ac:
        res = await ac.get("/boom")
    assert res.status_code == 500
    assert "secret" not in res.text
    assert res.json()["code"] == "INTERNAL_ERROR"
