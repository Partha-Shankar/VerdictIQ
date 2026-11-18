"""
Offline statute lookup API. Prefix `/statutes` (mounted at `/api`).

GET /api/statutes/search?q=
GET /api/statutes/map?act=ipc&number=302
GET /api/statutes/{act}/{number}
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.statute import MapSectionEndpointResponse, StatuteSearchResponse, StatutoryProvisionItem
from app.services.statutes.statute_service import StatuteService

router = APIRouter(prefix="/statutes", tags=["Statutes"])


@router.get(
    "/search",
    response_model=StatuteSearchResponse,
    status_code=status.HTTP_200_OK,
    summary="Search provisions by heading or text",
)
async def search_statutes(
    q: str = Query(..., min_length=1),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> StatuteSearchResponse:
    service = StatuteService(db)
    results = await service.search(q, limit=limit)
    return StatuteSearchResponse(query=q, results=results, count=len(results))


@router.get(
    "/map",
    status_code=status.HTTP_200_OK,
    summary="Map a section across the 2023 criminal codes (IPC↔BNS, CrPC↔BNSS, IEA↔BSA)",
)
async def map_section(
    act: str = Query(...),
    number: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> dict:
    service = StatuteService(db)
    payload = await service.map_section(act, number)
    # Validate shape without losing the `from` key.
    MapSectionEndpointResponse.model_validate(payload)
    return payload


@router.get(
    "/{act}/{number}",
    response_model=StatutoryProvisionItem,
    status_code=status.HTTP_200_OK,
    summary="Get a provision by act alias and number (offline)",
)
async def get_provision(
    act: str,
    number: str,
    db: AsyncSession = Depends(get_db),
) -> StatutoryProvisionItem:
    service = StatuteService(db)
    item = await service.get_provision(act, number)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Provision not found")
    return item
