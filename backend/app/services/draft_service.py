"""
AI-Powered Legal Draft Generator & Court PDF Export Service.
Generates customized Indian Court petitions, notices, and memos based on case facts,
integrating IndiaCode statutory provisions and authoritative precedents.
Provides live interactive editing and generates court-standard A4 PDF documents using PyMuPDF.
"""

from __future__ import annotations

import io
import json
import uuid
from typing import Any

import pymupdf

from app.core.logging import get_logger
from app.models.session import Judgment, ResearchSession
from app.schemas.draft import (
    ChronologyEntry,
    DraftExportPdfRequest,
    DraftGenerateRequest,
    DraftModel,
    DraftTemplateInfo,
)
from app.services.ai.base import AIRequest
from app.services.ai.exceptions import AISchemaParseError
from app.services.ai.factory import create_ai_provider
from app.services.statutes.dual_citation import dual_cite

logger = get_logger(__name__)


TEMPLATES_CATALOG: list[DraftTemplateInfo] = [
    DraftTemplateInfo(
        id="anticipatory_bail",
        name="Anticipatory Bail Application",
        description="Application for pre-arrest bail under Section 438 Cr.P.C. / Section 482 of the Bharatiya Nagarik Suraksha Sanhita (BNSS), 2023.",
        category="Criminal Litigation",
        defaultCourt="IN THE HIGH COURT OF JUDICATURE AT NEW DELHI",
        keySections=["Section 438 CrPC", "Section 482 BNSS 2023", "Article 21 Constitution of India", "Section 41A CrPC"],
        sampleFacts=(
            "The Applicant is a law-abiding citizen with clean antecedents who has been falsely implicated "
            "in FIR No. 102/2026 registered at P.S. Vasant Kunj under Sections 420/406/34 IPC (Sections 318(4)/316(2)/3(5) BNS). "
            "The dispute arises out of a purely commercial breach of contract. Investigating agency is threatening "
            "arrest without serving mandatory Section 41A CrPC notice. The Applicant undertakes to join investigation."
        ),
    ),
    DraftTemplateInfo(
        id="regular_bail",
        name="Regular Bail Application",
        description="Application for regular bail under Section 439 Cr.P.C. / Section 483 of BNSS, 2023.",
        category="Criminal Litigation",
        defaultCourt="IN THE COURT OF SESSIONS JUDGE AT PATIALA HOUSE COURTS, NEW DELHI",
        keySections=["Section 439 CrPC", "Section 483 BNSS 2023", "Article 21 Constitution of India"],
        sampleFacts=(
            "The Applicant has been languishing in judicial custody since 15 days in connection with FIR No. 45/2026. "
            "Investigation qua the applicant is complete and recovery has already been affected. No custodial interrogation "
            "is required. Co-accused with identical role has already been enlarged on bail by this Hon'ble Court."
        ),
    ),
    DraftTemplateInfo(
        id="quashing_petition",
        name="Petition for Quashing FIR / Charge Sheet",
        description="Petition under Section 482 Cr.P.C. / Section 528 BNSS, 2023 for quashing of FIR and consequential proceedings.",
        category="High Court Criminal Inherent Powers",
        defaultCourt="IN THE HIGH COURT OF JUDICATURE AT BOMBAY",
        keySections=["Section 482 CrPC", "Section 528 BNSS 2023", "Article 226 Constitution of India"],
        sampleFacts=(
            "The Petitioner seeks quashing of FIR No. 88/2026 registered at P.S. Bandra. Even if the allegations in the FIR "
            "are accepted in their entirety at face value, no prima facie cognizable offence of cheating or forgery is made out. "
            "The dispute is squarely civil in nature regarding delayed delivery of goods under a written supply agreement."
        ),
    ),
    DraftTemplateInfo(
        id="writ_petition",
        name="Writ Petition under Article 226",
        description="Writ Petition (Civil/Criminal) for enforcement of Fundamental Rights under Articles 14, 19, and 21.",
        category="Constitutional Law",
        defaultCourt="IN THE HIGH COURT OF DELHI AT NEW DELHI",
        keySections=["Article 226 Constitution of India", "Article 21", "Article 14", "Article 19"],
        sampleFacts=(
            "The Petitioner challenges the arbitrary, unreasoned, and ex-parte order passed by Respondent No. 1 canceling "
            "the petitioner's license without granting any opportunity of hearing or issuance of show cause notice, "
            "in flagrant violation of the principles of natural justice and Article 14 and 19(1)(g) of the Constitution."
        ),
    ),
    DraftTemplateInfo(
        id="ni_act_138_notice",
        name="Section 138 NI Act Statutory Demand Notice",
        description="Statutory Demand Notice under Section 138 of the Negotiable Instruments Act, 1881 for Cheque Dishonour.",
        category="Commercial & Negotiable Instruments",
        defaultCourt="BEFORE THE COURT OF CHIEF METROPOLITAN MAGISTRATE (FOR JURISDICTION)",
        keySections=["Section 138 NI Act 1881", "Section 141 NI Act", "Section 142 NI Act"],
        sampleFacts=(
            "Cheque No. 492011 dated 10.01.2026 for Rs. 8,50,000/- drawn on HDFC Bank was issued by the recipient towards "
            "discharge of legally enforceable debt for consultancy services. The cheque was dishonoured on presentation "
            "with remark 'Funds Insufficient' vide Bank Memo dated 14.01.2026. Calling upon recipient to pay within 15 days."
        ),
    ),
    DraftTemplateInfo(
        id="commercial_suit",
        name="Commercial Suit Plaint (Recovery of Money)",
        description="Plaint under Order VII Rule 1 read with Section 26 CPC and Section 6 of the Commercial Courts Act, 2015.",
        category="Civil & Commercial Litigation",
        defaultCourt="IN THE COMMERCIAL COURT / DISTRICT JUDGE (COMMERCIAL), SOUTH DISTRICT, SAKET, NEW DELHI",
        keySections=["Order VII Rule 1 CPC 1908", "Commercial Courts Act 2015", "Indian Contract Act 1872"],
        sampleFacts=(
            "Suit for recovery of Rs. 24,50,000/- along with pendente lite and future interest at 18% per annum against "
            "unpaid invoices for software development services rendered between March 2025 and December 2025. "
            "Pre-institution mediation under Section 12A Commercial Courts Act resulted in Non-Starter Report."
        ),
    ),
]


class DraftService:
    """Service to orchestrate AI legal draft generation and PDF compilation."""

    def get_templates(self) -> list[DraftTemplateInfo]:
        """Return catalog of available Indian legal draft templates."""
        return TEMPLATES_CATALOG

    async def generate_draft(
        self,
        payload: DraftGenerateRequest,
        session: ResearchSession | None = None,
        db: Any = None,
    ) -> DraftModel:
        """Generate a complete, structured legal draft based on case facts and precedents."""
        draft_id = f"draft_{uuid.uuid4().hex[:10]}"
        draft_type = payload.draftType

        # Precedents available from a linked research session (the only ones the LLM may cite)
        session_judgments = list(session.judgments or [])[:6] if session else []
        session_precedents = [
            f"{j.title}" + (f" [{j.citation}]" if j.citation else "") + (f" ({j.court})" if j.court else "")
            for j in session_judgments
        ]

        sys_prompt = (
            "You are a meticulous Indian litigation drafter. Draft formal pleadings per High Court practice. "
            "Never invent facts, dates, FIR numbers, case names or citations: use only what the user supplied "
            "and the listed precedents. Where information is missing, write '______' as a blank to be filled. "
            "Output valid JSON only."
        )
        user_prompt = (
            f"Draft type: {draft_type}\n"
            f"Court: {payload.court}\n"
            f"Petitioner: {payload.petitioner}\n"
            f"Respondent: {payload.respondent}\n"
            f"Case facts (from the user): {payload.caseFacts}\n"
            f"FIR details: {payload.firDetails or 'not provided'}\n"
            f"Statutory sections given by the user: {', '.join(payload.statutorySections) or 'none given'}\n"
            f"Precedents you MAY cite (only these): {'; '.join(session_precedents) or 'none — do not cite any case law'}\n\n"
            "Return JSON with keys: courtHeader, caseNumber, matterTitle, synopsis, "
            "chronology (list of {date, event} using only dates present in the facts), "
            "facts (list of numbered paragraphs restating the user's facts), statutoryProvisions (list), "
            "precedentsCited (list, subset of the allowed precedents), grounds (list, each starting with 'BECAUSE'), "
            "interimPrayer (string or null), mainPrayer (string), verification (string)."
        )
        res = await create_ai_provider().generate(
            AIRequest(
                prompt=user_prompt,
                system_prompt=sys_prompt,
                response_format="json_object",
                max_tokens=4096,
                metadata={"purpose": "legal_draft"},
            )
        )
        ai_json = res.parse_as_json()
        grounds = [str(g) for g in (ai_json.get("grounds") or []) if str(g).strip()]
        if len(grounds) < 2 or not str(ai_json.get("synopsis", "")).strip():
            raise AISchemaParseError(message="Draft response missing synopsis/grounds", provider=res.provider, model=res.model)

        chronology_items = [
            ChronologyEntry(date=str(c.get("date", "______")), event=str(c.get("event", "")))
            for c in (ai_json.get("chronology") or [])
            if isinstance(c, dict) and str(c.get("event", "")).strip()
        ]
        return DraftModel(
            id=draft_id,
            draftType=draft_type,
            courtHeader=ai_json.get("courtHeader") or payload.court.upper(),
            caseNumber=ai_json.get("caseNumber") or self._default_case_number(draft_type),
            matterTitle=ai_json.get("matterTitle") or self._default_matter_title(draft_type),
            petitioner=payload.petitioner,
            respondent=payload.respondent,
            synopsis=str(ai_json.get("synopsis", "")),
            chronology=chronology_items,
            facts=[str(f) for f in (ai_json.get("facts") or [payload.caseFacts])],
            statutoryProvisions=await dual_cite(
                [str(s) for s in (ai_json.get("statutoryProvisions") or payload.statutorySections)], db
            ),
            precedentsCited=self._vet_precedents(ai_json.get("precedentsCited") or [], session_judgments),
            grounds=grounds,
            interimPrayer=ai_json.get("interimPrayer") if payload.interimReliefNeeded else None,
            mainPrayer=ai_json.get("mainPrayer") or self._default_main_prayer(draft_type),
            verification=ai_json.get("verification") or self._default_verification(payload),
            advocateName=payload.advocateName or "______",
            advocateEnrollment=payload.advocateEnrollment or "______",
            advocateAddress=payload.advocateAddress or "______",
        )

    @staticmethod
    def _vet_precedents(cited: list[Any], session_judgments: list[Any]) -> list[str]:
        """Keep only precedents that match the linked session's judgments; flag anything else."""
        from app.services.legal_intel_service import _title_match

        vetted: list[str] = []
        for item in cited:
            text = str(item).strip()
            if not text:
                continue
            match = _title_match(text.split("[")[0].split("(")[0], session_judgments) if session_judgments else None
            if match is not None:
                vetted.append(f"{match.title}" + (f" [{match.citation}]" if match.citation else ""))
            else:
                vetted.append(f"{text} — ⚠️ not from your research session; verify the citation before filing")
        return list(dict.fromkeys(vetted))

    def _default_case_number(self, draft_type: str) -> str:
        if "anticipatory" in draft_type or "regular" in draft_type:
            return "BAIL APPLICATION NO. ______ OF 2026"
        if "quashing" in draft_type:
            return "CRIMINAL MISC. PETITION (MAIN) NO. ______ OF 2026"
        if "writ" in draft_type:
            return "WRIT PETITION (CIVIL / CRIMINAL) NO. ______ OF 2026"
        if "138" in draft_type:
            return "LEGAL DEMAND NOTICE REF NO. ADV/2026/138/01"
        return "COMMERCIAL SUIT NO. ______ OF 2026"

    def _default_matter_title(self, draft_type: str) -> str:
        if draft_type == "anticipatory_bail":
            return (
                "APPLICATION UNDER SECTION 438 OF THE CODE OF CRIMINAL PROCEDURE, 1973 "
                "READ WITH SECTION 482 OF THE BHARATIYA NAGARIK SURAKSHA SANHITA, 2023 "
                "FOR GRANT OF ANTICIPATORY BAIL TO THE APPLICANT"
            )
        if draft_type == "regular_bail":
            return (
                "APPLICATION UNDER SECTION 439 OF THE CODE OF CRIMINAL PROCEDURE, 1973 "
                "READ WITH SECTION 483 OF THE BHARATIYA NAGARIK SURAKSHA SANHITA, 2023 "
                "FOR ENLARGEMENT OF THE APPLICANT ON REGULAR BAIL"
            )
        if draft_type == "quashing_petition":
            return (
                "PETITION UNDER SECTION 482 OF THE CODE OF CRIMINAL PROCEDURE, 1973 "
                "READ WITH SECTION 528 OF THE BHARATIYA NAGARIK SURAKSHA SANHITA, 2023 "
                "FOR QUASHING OF FIR AND ALL CONSEQUENTIAL PROCEEDINGS ARISING THEREFROM"
            )
        if draft_type == "writ_petition":
            return (
                "WRIT PETITION UNDER ARTICLE 226 OF THE CONSTITUTION OF INDIA "
                "SEEKING ISSUANCE OF A WRIT OF CERTIORARI / MANDAMUS OR ANY OTHER APPROPRIATE WRIT"
            )
        if draft_type == "ni_act_138_notice":
            return (
                "STATUTORY DEMAND NOTICE UNDER CLAUSE (B) OF THE PROVISO TO SECTION 138 "
                "OF THE NEGOTIABLE INSTRUMENTS ACT, 1881 FOR DISHONOUR OF CHEQUE"
            )
        return "COMMERCIAL SUIT FOR RECOVERY OF MONEY UNDER ORDER VII RULE 1 READ WITH SECTION 26 CPC"

    def _default_main_prayer(self, draft_type: str) -> str:
        if "anticipatory" in draft_type:
            return (
                "WHEREFORE, in the light of the facts and grounds stated hereinabove, it is most respectfully prayed that "
                "this Hon'ble Court may graciously be pleased to:\n"
                "(a) Grant anticipatory bail to the Applicant, directing that in the event of arrest in connection with "
                "FIR No. / matter referred to above, the Applicant be released on bail on furnishing reasonable surety to the satisfaction of the IO / Court;\n"
                "(b) Pass any other or further order(s) which this Hon'ble Court may deem fit and proper in the interest of justice."
            )
        if "regular" in draft_type:
            return (
                "WHEREFORE, it is most respectfully prayed that this Hon'ble Court may graciously be pleased to:\n"
                "(a) Enlarge the Applicant on regular bail in connection with FIR No. / matter referred to above on such terms and conditions as this Court deems fit;\n"
                "(b) Pass any further order(s) deemed just and equitable in the interest of justice."
            )
        if "quashing" in draft_type:
            return (
                "WHEREFORE, it is most respectfully prayed that this Hon'ble Court may graciously be pleased to:\n"
                "(a) Quash and set aside the impugned FIR and all consequential criminal proceedings arising therefrom qua the Petitioner;\n"
                "(b) Pass any other relief deemed appropriate in the circumstances."
            )
        if "138" in draft_type:
            return (
                "I therefore call upon you, through this statutory notice, to pay the aforesaid cheque amount of Rs. _______ "
                "within 15 (fifteen) days from the receipt hereof, failing which my client shall initiate criminal prosecution "
                "against you under Section 138 read with Section 141 of the Negotiable Instruments Act, 1881 at your sole risk and costs."
            )
        return (
            "WHEREFORE, the Petitioner respectfully prays for issuance of a Writ of Certiorari / Mandamus quashing the impugned order "
            "and directing the Respondents to act in accordance with law."
        )

    def _default_verification(self, payload: DraftGenerateRequest) -> str:
        return (
            "I, the Deponent above named, do hereby solemnly affirm and state on oath that the contents of paragraphs 1 to 8 "
            "of the accompanying petition are true and correct to my personal knowledge, and paragraphs 9 to the end are based on legal "
            "advice received and believed to be true. No part of it is false and nothing material has been concealed therefrom.\n\n"
            "Verified at ______ on this ______ day of ______.\n\n"
            "DEPONENT"
        )

    def export_pdf(self, draft: DraftModel) -> bytes:
        """
        Compile the court draft into a professional, formal Indian Court standard A4 PDF using PyMuPDF.
        Features standard court margins, running headers, numbered paragraphs, bold headings, and signature blocks.
        """
        doc = pymupdf.open()
        page_width, page_height = pymupdf.paper_size("a4")  # 595.3 x 841.9 pt

        margin_left = 54.0
        margin_right = 54.0
        margin_top = 60.0
        margin_bottom = 54.0
        content_width = page_width - margin_left - margin_right

        current_page = doc.new_page(width=page_width, height=page_height)
        y = margin_top

        def check_page_break(needed_height: float) -> None:
            nonlocal current_page, y
            if y + needed_height > page_height - margin_bottom:
                current_page = doc.new_page(width=page_width, height=page_height)
                y = margin_top

        def draw_centered_text(text: str, font_size: float = 12.0, bold: bool = True) -> None:
            nonlocal y
            check_page_break(font_size * 2.0)
            font_name = "helv"
            rect = pymupdf.Rect(margin_left, y, page_width - margin_right, y + (font_size * 2.5))
            current_page.insert_textbox(
                rect,
                text,
                fontsize=font_size,
                fontname=font_name,
                align=pymupdf.TEXT_ALIGN_CENTER,
            )
            y += font_size * 1.8

        def draw_section_heading(title: str) -> None:
            nonlocal y
            check_page_break(35.0)
            y += 8.0
            # Draw a light rule above
            current_page.draw_line(
                pymupdf.Point(margin_left, y),
                pymupdf.Point(page_width - margin_right, y),
                color=(0.2, 0.25, 0.35),
                width=0.75,
            )
            y += 6.0
            rect = pymupdf.Rect(margin_left, y, page_width - margin_right, y + 20)
            current_page.insert_textbox(
                rect,
                title.upper(),
                fontsize=11.0,
                fontname="helv",
                align=pymupdf.TEXT_ALIGN_LEFT,
                color=(0.1, 0.15, 0.3),
            )
            y += 18.0

        def draw_paragraph(text: str, font_size: float = 10.0, indent: float = 0.0) -> None:
            nonlocal y
            # Approximate line wrapping height
            chars_per_line = int((content_width - indent) / (font_size * 0.48))
            lines = max(1, len(text) // chars_per_line + 1)
            para_height = lines * (font_size * 1.45) + 6.0

            check_page_break(para_height)
            rect = pymupdf.Rect(margin_left + indent, y, page_width - margin_right, y + para_height + 15)
            current_page.insert_textbox(
                rect,
                text,
                fontsize=font_size,
                fontname="helv",
                align=pymupdf.TEXT_ALIGN_JUSTIFY,
            )
            y += lines * (font_size * 1.45) + 6.0

        # --- 1. Court Heading ---
        draw_centered_text(draft.courtHeader, font_size=12.5, bold=True)
        draw_centered_text(draft.caseNumber, font_size=11.0, bold=True)
        y += 4.0

        # --- 2. Cause Title / Memo of Parties ---
        draw_section_heading("IN THE MATTER OF")
        draw_paragraph(f"PETITIONER / APPLICANT:\n{draft.petitioner}", font_size=10.0, indent=12.0)
        draw_centered_text("...VERSUS...", font_size=10.0, bold=True)
        draw_paragraph(f"RESPONDENT / STATE:\n{draft.respondent}", font_size=10.0, indent=12.0)

        # --- 3. Petition Title ---
        y += 6.0
        draw_centered_text(draft.matterTitle, font_size=11.0, bold=True)
        y += 6.0

        # --- 4. Synopsis ---
        draw_section_heading("I. SYNOPSIS & URGENT GROUNDS")
        draw_paragraph(draft.synopsis, font_size=10.0)

        # --- 5. Chronology of Dates & Events ---
        if draft.chronology:
            draw_section_heading("II. LIST OF DATES & EVENTS")
            for c in draft.chronology:
                draw_paragraph(f"• {c.date}: {c.event}", font_size=9.5, indent=8.0)

        # --- 6. Statement of Facts ---
        draw_section_heading("III. STATEMENT OF MATERIAL FACTS")
        for f in draft.facts:
            draw_paragraph(f, font_size=9.5)

        # --- 7. Statutory Provisions & Landmark Precedents ---
        if draft.statutoryProvisions or draft.precedentsCited:
            draw_section_heading("IV. STATUTORY PROVISIONS & BINDING PRECEDENTS")
            if draft.statutoryProvisions:
                draw_paragraph(f"RELEVANT STATUTES: {', '.join(draft.statutoryProvisions)}", font_size=9.5, indent=4.0)
            for p in draft.precedentsCited:
                draw_paragraph(f"[PRECEDENT] {p}", font_size=9.0, indent=8.0)

        # --- 8. Grounds for Relief ---
        draw_section_heading("V. GROUNDS FOR RELIEF")
        for idx, g in enumerate(draft.grounds):
            prefix = chr(ord('A') + idx) if idx < 26 else str(idx + 1)
            ground_text = g if g.strip().startswith("BECAUSE") else f"BECAUSE {g}"
            draw_paragraph(f"{prefix}. {ground_text}", font_size=9.5, indent=6.0)

        # --- 9. Prayer ---
        draw_section_heading("VI. PRAYER")
        if draft.interimPrayer:
            draw_paragraph(f"AD-INTERIM RELIEF:\n{draft.interimPrayer}", font_size=9.5, indent=8.0)
            y += 4.0
        draw_paragraph(f"FINAL RELIEF:\n{draft.mainPrayer}", font_size=9.5, indent=8.0)

        # --- 10. Verification / Affidavit ---
        draw_section_heading("VII. VERIFICATION AFFIDAVIT")
        draw_paragraph(draft.verification, font_size=9.0, indent=4.0)

        # --- 11. Signature Block ---
        check_page_break(80.0)
        y += 15.0
        sig_rect = pymupdf.Rect(page_width - margin_right - 250, y, page_width - margin_right, y + 80)
        sig_text = (
            f"FILED BY:\n"
            f"{draft.advocateName}\n"
            f"Advocate on Record / Counsel\n"
            f"Enrollment No: {draft.advocateEnrollment}\n"
            f"{draft.advocateAddress}"
        )
        current_page.insert_textbox(
            sig_rect,
            sig_text,
            fontsize=9.0,
            fontname="helv",
            align=pymupdf.TEXT_ALIGN_RIGHT,
        )

        # --- Add Running Header & Footer to All Pages ---
        total_pages = len(doc)
        for i, page in enumerate(doc):
            header_rect = pymupdf.Rect(margin_left, 24, page_width - margin_right, 40)
            page.insert_textbox(
                header_rect,
                f"VERDICTIQ COURT DRAFT — {draft.draftType.upper().replace('_', ' ')}",
                fontsize=8.0,
                fontname="helv",
                align=pymupdf.TEXT_ALIGN_LEFT,
                color=(0.4, 0.45, 0.5),
            )
            page.draw_line(
                pymupdf.Point(margin_left, 42),
                pymupdf.Point(page_width - margin_right, 42),
                color=(0.8, 0.8, 0.85),
                width=0.5,
            )

            footer_rect = pymupdf.Rect(margin_left, page_height - 35, page_width - margin_right, page_height - 18)
            page.insert_textbox(
                footer_rect,
                f"Page {i + 1} of {total_pages} | Prepared with VerdictIQ Legal Intelligence Engine",
                fontsize=8.0,
                fontname="helv",
                align=pymupdf.TEXT_ALIGN_CENTER,
                color=(0.4, 0.45, 0.5),
            )

        pdf_bytes = doc.tobytes()
        doc.close()
        return pdf_bytes


draft_service = DraftService()
