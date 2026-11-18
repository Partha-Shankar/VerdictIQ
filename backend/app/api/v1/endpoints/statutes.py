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
from app.schemas.statute import (
    MapSectionEndpointResponse,
    StatuteSearchResponse,
    StatutoryProvisionItem,
    TransitionRequest,
    TransitionResponse,
)
from app.services.statutes.normalizer import extract_provisions
from app.services.statutes.statute_service import StatuteService
from app.services.statutes.transition_engine import which_code_applies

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


@router.post(
    "/transition",
    response_model=TransitionResponse,
    status_code=status.HTTP_200_OK,
    summary="Which code applies (IPC/BNS, CrPC/BNSS, IEA/BSA) for dates straddling 1 July 2024",
)
async def transition(
    body: TransitionRequest,
    db: AsyncSession = Depends(get_db),
) -> dict:
    service = StatuteService(db)
    section_ids: list[str] = []
    for raw in body.sections:
        if ":" in raw:
            section_ids.append(raw.strip().lower())
        else:
            extracted = extract_provisions(raw)
            section_ids.extend(extracted or [raw.strip().lower()])

    mapping_table: dict[str, list[dict]] = {}
    for pid in section_ids:
        if ":" not in pid:
            mapping_table[pid] = []
            continue
        act, number = pid.split(":", 1)
        mapped = await service.map_section(act, number)
        out: list[dict] = []
        for item in mapped.get("to") or []:
            out.append(
                {
                    "id": f"{item['act']}:{item['number']}",
                    "verified": bool(mapped.get("verified")),
                    "heading": item.get("heading") or "",
                    "note": item.get("note") or "",
                }
            )
        mapping_table[pid] = out

    result = which_code_applies(
        offence_date=body.offence_date,
        fir_date=body.fir_date,
        proceeding_stage=body.proceeding_stage,
        proceeding_started_on=body.proceeding_started_on,
        sections=section_ids,
        mappings=mapping_table,
    )
    result.pop("contested_new_proceeding", None)
    TransitionResponse.model_validate(result)
    return result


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
