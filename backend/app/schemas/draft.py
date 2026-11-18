"""
Pydantic Schemas for AI-Powered Legal Draft Generator.
Covers draft generation requests, structured draft document model, and PDF export requests.
"""

from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field


class ChronologyEntry(BaseModel):
    """Single chronological date and event entry in legal petition."""

    date: str = Field(..., description="Date or time period, e.g. '12.01.2026'")
    event: str = Field(..., description="Factual event description")


class DraftGenerateRequest(BaseModel):
    """Payload to generate a customized legal draft."""

    draftType: str = Field(
        ...,
        description="Type of draft: 'anticipatory_bail', 'regular_bail', 'quashing_petition', 'writ_petition', 'ni_act_138_notice', 'commercial_suit', 'written_submissions'",
    )
    court: str = Field(
        default="IN THE HIGH COURT OF JUDICATURE AT NEW DELHI",
        description="Target court name or forum",
    )
    petitioner: str = Field(
        ...,
        description="Petitioner/Applicant name, age, address, e.g. 'Ramesh Sharma, S/o Late Shri K.L. Sharma, R/o C-45, Vasant Kunj, New Delhi'",
    )
    respondent: str = Field(
        ...,
        description="Respondent/Opposite party name, e.g. 'State (NCT of Delhi) Through Sho P.S. Vasant Kunj & Anr.'",
    )
    caseFacts: str = Field(
        ...,
        description="Core case facts, chronological background, and grounds",
    )
    firDetails: str | None = Field(
        default=None,
        description="FIR Number, Date, and Police Station if criminal matter",
    )
    statutorySections: list[str] = Field(
        default_factory=list,
        description="Statutory provisions, e.g. ['Section 438 CrPC / 482 BNSS', 'Section 420 IPC / 318 BNS']",
    )
    sessionId: str | None = Field(
        default=None,
        description="Optional research session ID to automatically pull landmark precedents and analysis",
    )
    advocateName: str | None = Field(
        default="Advocate Partha Shankar & Associates",
        description="Advocate on Record / Counsel name",
    )
    advocateEnrollment: str | None = Field(
        default="D/1842/2019 (Bar Council of Delhi)",
        description="Advocate Enrollment Number",
    )
    advocateAddress: str | None = Field(
        default="Chamber No. 412, Lawyers Chambers Block, High Court, New Delhi",
        description="Advocate Chamber / Office Address",
    )
    interimReliefNeeded: bool = Field(
        default=True,
        description="Whether an ad-interim prayer (e.g. stay on arrest) should be formulated",
    )


class DraftModel(BaseModel):
    """Complete, structured Indian legal draft document."""

    id: str = Field(..., description="Unique draft identifier")
    draftType: str = Field(..., description="Draft type category")
    courtHeader: str = Field(..., description="Official Court Header / Top Title")
    caseNumber: str = Field(default="Criminal Misc. Bail Application No. ______ of 2026")
    matterTitle: str = Field(..., description="Petition / Notice title")
    petitioner: str = Field(..., description="Petitioner / Applicant details")
    respondent: str = Field(..., description="Respondent / State details")
    synopsis: str = Field(..., description="Synopsis and urgent relief grounds")
    chronology: list[ChronologyEntry] = Field(default_factory=list)
    facts: list[str] = Field(default_factory=list, description="Numbered paragraphs of facts")
    statutoryProvisions: list[str] = Field(default_factory=list, description="Cited statutory sections")
    precedentsCited: list[str] = Field(default_factory=list, description="Authoritative precedents cited with ratios")
    grounds: list[str] = Field(default_factory=list, description="Numbered grounds starting with BECAUSE")
    interimPrayer: str | None = Field(default=None, description="Ad-interim ex-parte prayer")
    mainPrayer: str = Field(..., description="Substantive final prayer")
    verification: str = Field(..., description="Solemn verification affidavit clause")
    advocateName: str = Field(default="Advocate Partha Shankar")
    advocateEnrollment: str = Field(default="D/1842/2019")
    advocateAddress: str = Field(default="Chamber No. 412, Lawyers Chambers Block, High Court")


class DraftExportPdfRequest(BaseModel):
    """Payload to export a draft (with user edits) directly as a PDF document."""

    draft: DraftModel


class DraftTemplateInfo(BaseModel):
    """Metadata describing an available draft template."""

    id: str
    name: str
    description: str
    category: str
    defaultCourt: str
    keySections: list[str]
    sampleFacts: str
