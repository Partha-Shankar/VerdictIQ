"""Pydantic schemas for the offline statute lookup API (Prompt A GET endpoints)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class MappingItem(BaseModel):
    """One row of an IPC↔BNS (etc.) correspondence table."""

    from_act: str
    from_number: str
    to_act: str
    to_number: str
    note: str = ""
    verified: bool = False
    source: str = ""


class StatutoryProvisionItem(BaseModel):
    """
    Exact shape already used by the UI (`StatutoryProvisionItem`) and
    `ecourt_service.StatuteProvision`. Lane A consumes this; do not rename fields.
    """

    act_id: str
    act_title: str
    provision_type: str = "section"
    number: str
    heading: str
    text: str
    html: str = ""
    url: str = ""
    in_force: bool = True
    judgments: list[dict[str, Any]] = Field(default_factory=list)
    mappings: list[MappingItem] = Field(default_factory=list)


class StatuteSearchResponse(BaseModel):
    query: str
    results: list[StatutoryProvisionItem]
    count: int


class MapSectionEndpointResponse(BaseModel):
    from_: dict[str, str] = Field(alias="from")
    to: list[dict[str, str]]
    verified: bool
    source: str

    model_config = {"populate_by_name": True}


class TransitionRequest(BaseModel):
    offence_date: str
    fir_date: str | None = None
    proceeding_stage: str
    proceeding_started_on: str | None = None
    sections: list[str] = Field(default_factory=list)


class ConvertedSection(BaseModel):
    from_: str = Field(alias="from")
    to: list[dict]
    verified: bool

    model_config = {"populate_by_name": True}


class TransitionReasoning(BaseModel):
    rule: str
    provision: str
    explanation: str


class TransitionResponse(BaseModel):
    substantive_law: str
    procedural_law: str
    evidence_law: str
    converted_sections: list[dict]
    dual_citation_text: str
    reasoning: list[TransitionReasoning]
    warnings: list[str]
