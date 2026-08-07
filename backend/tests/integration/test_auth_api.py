"""
Integration tests for authentication endpoints:
POST /api/auth/register
POST /api/auth/login
POST /api/auth/logout
POST /api/auth/refresh
GET  /api/auth/me
"""

from __future__ import annotations

import pytest
from app.core.security import REFRESH_COOKIE_NAME
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_register_success(client: AsyncClient) -> None:
    payload = {
        "firstName": "Priya",
        "lastName": "Deshmukh",
        "email": "priya@deshmukhlaw.com",
        "password": "Password123!",
        "organization": "Deshmukh Legal",
        "practiceArea": "litigation",
    }

    response = await client.post("/api/auth/register", json=payload)
    assert response.status_code == 201

    data = response.json()
    assert "accessToken" in data
    assert data["user"]["email"] == "priya@deshmukhlaw.com"
    assert data["user"]["firstName"] == "Priya"
    assert data["user"]["fullName"] == "Priya Deshmukh"
    assert data["user"]["practiceArea"] == "litigation"
    assert data["user"]["plan"] == "free"

    # Verify refresh token cookie is set
    assert REFRESH_COOKIE_NAME in response.cookies


@pytest.mark.asyncio
async def test_register_duplicate_email(client: AsyncClient) -> None:
    payload = {
        "firstName": "Priya",
        "lastName": "Deshmukh",
        "email": "duplicate@law.com",
        "password": "Password123!",
        "organization": "Deshmukh Legal",
        "practiceArea": "corporate",
    }

    # First register succeeds
    res1 = await client.post("/api/auth/register", json=payload)
    assert res1.status_code == 201

    # Second register fails 409
    res2 = await client.post("/api/auth/register", json=payload)
    assert res2.status_code == 409
    assert "already exists" in res2.json()["detail"]


@pytest.mark.asyncio
async def test_login_success(client: AsyncClient) -> None:
    # First register
    register_payload = {
        "firstName": "Amit",
        "lastName": "Verma",
        "email": "amit@vermalaw.in",
        "password": "MySecretPassword123",
        "organization": "Verma Advocates",
        "practiceArea": "criminal",
    }
    await client.post("/api/auth/register", json=register_payload)

    # Login
    login_payload = {
        "email": "amit@vermalaw.in",
        "password": "MySecretPassword123",
        "rememberMe": True,
    }
    response = await client.post("/api/auth/login", json=login_payload)
    assert response.status_code == 200

    data = response.json()
    assert "accessToken" in data
    assert data["user"]["email"] == "amit@vermalaw.in"
    assert REFRESH_COOKIE_NAME in response.cookies


@pytest.mark.asyncio
async def test_login_invalid_credentials(client: AsyncClient) -> None:
    payload = {
        "email": "nonexistent@law.com",
        "password": "WrongPassword123",
    }
    response = await client.post("/api/auth/login", json=payload)
    assert response.status_code == 401
    assert "Invalid email or password" in response.json()["detail"]


@pytest.mark.asyncio
async def test_get_me(client: AsyncClient) -> None:
    register_payload = {
        "firstName": "Suresh",
        "lastName": "Nair",
        "email": "suresh@nair.in",
        "password": "Password123!",
        "organization": "Nair Chambers",
        "practiceArea": "tax",
    }
    reg_res = await client.post("/api/auth/register", json=register_payload)
    access_token = reg_res.json()["accessToken"]

    # Call /auth/me with Bearer token
    headers = {"Authorization": f"Bearer {access_token}"}
    response = await client.get("/api/auth/me", headers=headers)
    assert response.status_code == 200
    user_data = response.json()
    assert user_data["email"] == "suresh@nair.in"
    assert user_data["practiceArea"] == "tax"


@pytest.mark.asyncio
async def test_refresh_token_flow(client: AsyncClient) -> None:
    register_payload = {
        "firstName": "Neha",
        "lastName": "Kapoor",
        "email": "neha@kapoor.com",
        "password": "Password123!",
        "organization": "Kapoor & Co",
        "practiceArea": "ip",
    }
    reg_res = await client.post("/api/auth/register", json=register_payload)

    # Call /auth/refresh with the cookie received from registration
    response = await client.post("/api/auth/refresh", cookies=reg_res.cookies)
    assert response.status_code == 200
    data = response.json()
    assert "accessToken" in data
    assert REFRESH_COOKIE_NAME in response.cookies


@pytest.mark.asyncio
async def test_logout(client: AsyncClient) -> None:
    register_payload = {
        "firstName": "Karan",
        "lastName": "Mehta",
        "email": "karan@mehtalaw.com",
        "password": "Password123!",
        "organization": "Mehta Law",
        "practiceArea": "real_estate",
    }
    reg_res = await client.post("/api/auth/register", json=register_payload)
    token = reg_res.json()["accessToken"]

    headers = {"Authorization": f"Bearer {token}"}
    response = await client.post("/api/auth/logout", headers=headers)
    assert response.status_code == 204
