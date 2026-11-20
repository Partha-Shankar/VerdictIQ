"""
FastAPI V1 Aggregator Router.
Registers all resource endpoints (Auth, Research, Bookmarks, Dashboard, Profile).
"""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.endpoints.analytics import router as analytics_router
from app.api.v1.endpoints.auth import router as auth_router
from app.api.v1.endpoints.bookmarks import router as bookmarks_router
from app.api.v1.endpoints.cases import router as cases_router
from app.api.v1.endpoints.chat import router as chat_router
from app.api.v1.endpoints.dashboard import router as dashboard_router
from app.api.v1.endpoints.drafts import router as drafts_router
from app.api.v1.endpoints.profile import router as profile_router
from app.api.v1.endpoints.public import router as public_router
from app.api.v1.endpoints.research import router as research_router
from app.api.v1.endpoints.sources import router as sources_router
from app.api.v1.endpoints.statutes import router as statutes_router
from app.api.v1.endpoints.verify import router as verify_router

api_router = APIRouter()

api_router.include_router(auth_router)
api_router.include_router(research_router)
api_router.include_router(bookmarks_router)
api_router.include_router(dashboard_router)
api_router.include_router(profile_router)
api_router.include_router(analytics_router)
api_router.include_router(chat_router)
api_router.include_router(drafts_router)
api_router.include_router(statutes_router)
api_router.include_router(verify_router)
api_router.include_router(public_router)
api_router.include_router(cases_router)
api_router.include_router(sources_router)
