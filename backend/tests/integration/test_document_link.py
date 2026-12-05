"""Opening the uploaded PDF from a matter: an authenticated JSON link (a plain <a href> cannot send the Bearer token)."""

from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token
from app.models.session import ResearchSession, UploadedDocument
from app.models.user import PracticeArea
from app.services.user_service import UserService


async def _matter_with_document(db: AsyncSession, user_id: str, storage_key: str) -> ResearchSession:
    s = ResearchSession(user_id=user_id, title="PDF matter", status="complete", case_facts="facts from the petition " * 5)
    db.add(s)
    await db.flush()
    db.add(UploadedDocument(session_id=s.id, file_name="petition.pdf", file_size=1234, mime_type="application/pdf",
                            storage_key=storage_key.format(sid=s.id), extracted_text="text"))
    await db.commit()
    return s


@pytest.mark.asyncio
async def test_stored_document_gives_a_short_lived_link(client: AsyncClient, auth_headers: dict, db_session: AsyncSession, test_user, monkeypatch) -> None:
    monkeypatch.setattr(
        "app.services.storage.r2_storage.StorageService.generate_presigned_url",
        lambda self, key, expiration_seconds=3600: f"https://r2.example/{key}?X-Amz-Expires={expiration_seconds}",
    )
    s = await _matter_with_document(db_session, test_user.id, "uploads/u/{sid}/petition.pdf")

    detail = (await client.get(f"/api/research/{s.id}", headers=auth_headers)).json()["uploadedDocument"]
    assert detail["storageUrl"] == f"/api/research/{s.id}/document"  # not the old /api/v1 path
    assert detail["stored"] is True

    res = await client.get(f"/api/research/{s.id}/document", headers=auth_headers)
    assert res.status_code == 200
    assert res.json()["url"].startswith(f"https://r2.example/uploads/u/{s.id}/petition.pdf")
    assert res.json()["fileName"] == "petition.pdf"


@pytest.mark.asyncio
async def test_unstored_document_says_so(client: AsyncClient, auth_headers: dict, db_session: AsyncSession, test_user) -> None:
    s = await _matter_with_document(db_session, test_user.id, "local/{sid}/petition.pdf")
    assert (await client.get(f"/api/research/{s.id}", headers=auth_headers)).json()["uploadedDocument"]["stored"] is False
    res = await client.get(f"/api/research/{s.id}/document", headers=auth_headers)
    assert res.status_code == 404
    assert "not kept" in res.json()["detail"]


@pytest.mark.asyncio
async def test_another_users_document_is_not_found(client: AsyncClient, db_session: AsyncSession, test_user) -> None:
    s = await _matter_with_document(db_session, test_user.id, "uploads/u/{sid}/petition.pdf")
    other = await UserService(db_session).create(email="other@example.com", password="TestPassword123!", first_name="O",
                                                 last_name="T", organization="", practice_area=PracticeArea.LITIGATION)
    await db_session.commit()
    headers = {"Authorization": f"Bearer {create_access_token(user_id=other.id)}"}
    assert (await client.get(f"/api/research/{s.id}/document", headers=headers)).status_code == 404
