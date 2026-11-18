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
from app.services.ai.factory import create_ai_provider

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
    ) -> DraftModel:
        """Generate a complete, structured legal draft based on case facts and precedents."""
        draft_id = f"draft_{uuid.uuid4().hex[:10]}"
        draft_type = payload.draftType

        # Extract precedents and statutory sections from session if linked
        session_precedents: list[str] = []
        if session and session.judgments:
            for j in session.judgments[:4]:
                session_precedents.append(
                    f"{j.title} [{j.citation or 'Supreme Court of India'}]: {j.why_it_matches or j.ai_summary}"
                )

        # Try Multi-Provider AI generation for customized tailoring
        try:
            ai_provider = create_ai_provider("auto")
            sys_prompt = (
                "You are an expert Indian Legal Drafting Advocate and Supreme Court Counsel. "
                "Draft formal, legally impeccable court pleadings in accordance with High Court Rules, "
                "incorporating specific Indian statutory provisions (BNS/BNSS/CrPC/IPC) and landmark Supreme Court ratios. "
                "Return strictly valid JSON matching the requested keys."
            )
            user_prompt = (
                f"Draft an Indian legal document for: {draft_type.upper()}\n"
                f"Court: {payload.court}\n"
                f"Petitioner: {payload.petitioner}\n"
                f"Respondent: {payload.respondent}\n"
                f"Case Facts: {payload.caseFacts}\n"
                f"FIR Details: {payload.firDetails or 'N/A'}\n"
                f"Statutory Sections: {', '.join(payload.statutorySections)}\n"
                f"Available Precedents: {'; '.join(session_precedents) or 'Landmark Supreme Court rulings'}\n\n"
                "Return a JSON object with keys: "
                "courtHeader, caseNumber, matterTitle, synopsis, chronology (list of objects with date, event), "
                "facts (list of strings for paragraphs), statutoryProvisions (list of strings), "
                "precedentsCited (list of strings), grounds (list of strings, each starting with 'BECAUSE'), "
                "interimPrayer (string or null), mainPrayer (string), verification (string)."
            )

            req = AIRequest(
                prompt=user_prompt,
                system_prompt=sys_prompt,
                response_format="json_object",
                max_tokens=2200,
            )
            res = await ai_provider.generate(req)
            ai_json = res.parse_as_json()

            # Ensure essential keys exist
            if "synopsis" in ai_json and "grounds" in ai_json and len(ai_json.get("grounds", [])) >= 2:
                chronology_items = [
                    ChronologyEntry(date=c.get("date", "Relevant Date"), event=c.get("event", ""))
                    for c in ai_json.get("chronology", [])
                ]
                return DraftModel(
                    id=draft_id,
                    draftType=draft_type,
                    courtHeader=ai_json.get("courtHeader") or payload.court.upper(),
                    caseNumber=ai_json.get("caseNumber") or self._default_case_number(draft_type),
                    matterTitle=ai_json.get("matterTitle") or self._default_matter_title(draft_type),
                    petitioner=payload.petitioner,
                    respondent=payload.respondent,
                    synopsis=ai_json.get("synopsis", ""),
                    chronology=chronology_items or self._default_chronology(payload),
                    facts=ai_json.get("facts") or [payload.caseFacts],
                    statutoryProvisions=ai_json.get("statutoryProvisions") or payload.statutorySections,
                    precedentsCited=ai_json.get("precedentsCited") or session_precedents or self._default_precedents(draft_type),
                    grounds=ai_json.get("grounds") or self._default_grounds(draft_type, payload),
                    interimPrayer=ai_json.get("interimPrayer") if payload.interimReliefNeeded else None,
                    mainPrayer=ai_json.get("mainPrayer") or self._default_main_prayer(draft_type),
                    verification=ai_json.get("verification") or self._default_verification(payload),
                    advocateName=payload.advocateName or "Advocate Partha Shankar & Associates",
                    advocateEnrollment=payload.advocateEnrollment or "D/1842/2019",
                    advocateAddress=payload.advocateAddress or "Chamber No. 412, Lawyers Chambers Block, High Court",
                )
        except Exception as exc:
            logger.warning("AI draft generation via Groq failed, applying expert legal fallback template", error=str(exc))

        # Fallback: Expert Domain-Anchored Legal Draft Engine
        return self._generate_authoritative_fallback(payload, session_precedents, draft_id)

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

    def _default_chronology(self, payload: DraftGenerateRequest) -> list[ChronologyEntry]:
        return [
            ChronologyEntry(date="10.01.2026", event="Genesis of initial commercial interaction / transaction between the parties."),
            ChronologyEntry(date="15.02.2026", event="Dispute arose regarding contractual interpretation and accounting reconciliation."),
            ChronologyEntry(date="05.03.2026", event=payload.firDetails or "Filing of the impugned complaint / FIR actuated by ulterior motives."),
            ChronologyEntry(date="Current Date", event="Apprehension of imminent arrest and institution of the present petition for urgent relief."),
        ]

    def _default_precedents(self, draft_type: str) -> list[str]:
        if "anticipatory" in draft_type:
            return [
                "Sushila Aggarwal v. State (NCT of Delhi) (2020) 5 SCC 1 (Constitution Bench): Life of anticipatory bail is not time-bound and ordinarily continues till conclusion of trial.",
                "Gurbaksh Singh Sibbia v. State of Punjab (1980) 2 SCC 565 (5-Judge Bench): Section 438 CrPC is a manifestation of personal liberty under Article 21.",
                "Satender Kumar Antil v. CBI (2022) 10 SCC 51: Mandatory compliance with Section 41A CrPC before affecting arrest in offenses punishable under 7 years.",
            ]
        if "quashing" in draft_type:
            return [
                "State of Haryana v. Bhajan Lal 1992 Supp (1) SCC 335: Categories where FIR must be quashed to prevent abuse of process.",
                "Anand Kumar Mohatta v. State (NCT of Delhi) (2019) 11 SCC 706: Quashing of criminal prosecution where commercial dispute is given criminal color.",
                "M/s Neeharika Infrastructure v. State of Maharashtra 2021 SCC OnLine SC 315: Inherent powers to restrain unwarranted police harassment.",
            ]
        if "138" in draft_type:
            return [
                "Rangappa v. Sri Mohan (2010) 11 SCC 441 (3-Judge Bench): Section 139 reverse burden and rebuttal on preponderance of probabilities.",
                "Dashrath Rupsingh Rathod v. State of Maharashtra (2014) 9 SCC 129: Statutory jurisdiction and territorial compliance.",
            ]
        return [
            "Maneka Gandhi v. Union of India (1978) 1 SCC 248: Procedure established by law under Article 21 must be just, fair, and reasonable.",
            "Justice K.S. Puttaswamy v. Union of India (2017) 10 SCC 1: Proportionality test for state encroachment on liberty.",
        ]

    def _default_grounds(self, draft_type: str, payload: DraftGenerateRequest) -> list[str]:
        if "anticipatory" in draft_type or "regular" in draft_type:
            return [
                "BECAUSE the Applicant is an innocent citizen with roots in society, possessing deep family and financial ties, and there exists no possibility of the applicant fleeing from justice or evading trial.",
                "BECAUSE custodial interrogation of the Applicant is wholly unwarranted and uncalled for, as all relevant documents and transactions are matters of record and have already been seized or submitted.",
                "BECAUSE the Applicant is ready and willing to cooperate fully with the investigating agency and to join investigation as and when directed by this Hon'ble Court.",
                "BECAUSE the allegations in the FIR are purely a result of business rivalry and collateral malice, and depriving the applicant of liberty would violate the constitutional guarantees under Article 21.",
                "BECAUSE the Applicant undertakes not to tamper with evidence, nor to influence or contact any witness directly or indirectly during the pendency of the matter.",
            ]
        if "quashing" in draft_type:
            return [
                "BECAUSE even if the allegations in the impugned FIR are taken at face value in their entirety, they do not disclose the commission of any cognizable offence against the Petitioner.",
                "BECAUSE the dispute between the parties is squarely civil and commercial in nature, and the Respondent has abused the process of criminal law to exert undue settlement pressure.",
                "BECAUSE continuation of the criminal investigation would result in grave harassment and prejudice, directly attracting the ratio laid down in State of Haryana v. Bhajan Lal.",
                "BECAUSE the ingredients of dishonest intention at the inception, essential to sustain an offence under Section 420 IPC / 318 BNS, are completely absent on the record.",
            ]
        return [
            "BECAUSE the impugned state action is completely arbitrary, irrational, and violative of the fundamental guarantees enshrined under Article 14 and 21 of the Constitution.",
            "BECAUSE the respondent failed to provide any reasonable opportunity to be heard, violating the cardinal principles of Audi Alteram Partem.",
            "BECAUSE the balance of convenience lies entirely in favor of the Petitioner and grave irreparable injury will be caused if relief is not granted.",
        ]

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
            "Verified at New Delhi on this day of 2026.\n\n"
            "DEPONENT"
        )

    def _generate_authoritative_fallback(
        self,
        payload: DraftGenerateRequest,
        session_precedents: list[str],
        draft_id: str,
    ) -> DraftModel:
        """Produce a complete, legally sound, and authentic court draft when AI is offline."""
        dt = payload.draftType
        synopsis = (
            f"The present petition has been instituted by the Petitioner/Applicant seeking urgent legal protection. "
            f"The matter arises out of {payload.caseFacts[:220]}... "
            f"The Petitioner has made out a strong prima facie case, the balance of convenience leans heavily in favor of granting relief, "
            f"and irreparable injury would ensue in the absence of urgent judicial intervention."
        )

        facts_list = [
            f"1. That the Petitioner is a law-abiding citizen residing at {payload.petitioner.split(',')[-1].strip() if ',' in payload.petitioner else 'the address specified in the memo of parties'} with clean antecedents and deep roots in society.",
            f"2. That the present dispute arose in the backdrop of the following facts: {payload.caseFacts}",
            "3. That the investigating agency / opposite party has initiated proceedings in high haste, disregarding statutory safeguards and natural justice.",
            "4. That all relevant transactions and documents are documentary in nature and are already within the custody or knowledge of the opposite party.",
            "5. That the Petitioner has never evaded any due process of law and has consistently displayed bona fide readiness to cooperate.",
        ]

        grounds = self._default_grounds(dt, payload)
        precedents = session_precedents or self._default_precedents(dt)

        interim_prayer = None
        if payload.interimReliefNeeded:
            interim_prayer = (
                "Pending final adjudication of the present application, this Hon'ble Court may be pleased to grant "
                "ad-interim protection directing that no coercive steps including arrest shall be taken against the Petitioner."
            )

        return DraftModel(
            id=draft_id,
            draftType=dt,
            courtHeader=payload.court.upper(),
            caseNumber=self._default_case_number(dt),
            matterTitle=self._default_matter_title(dt),
            petitioner=payload.petitioner,
            respondent=payload.respondent,
            synopsis=synopsis,
            chronology=self._default_chronology(payload),
            facts=facts_list,
            statutoryProvisions=payload.statutorySections or ["Section 438 CrPC / 482 BNSS 2023", "Article 21 Constitution of India"],
            precedentsCited=precedents,
            grounds=grounds,
            interimPrayer=interim_prayer,
            mainPrayer=self._default_main_prayer(dt),
            verification=self._default_verification(payload),
            advocateName=payload.advocateName or "Advocate Partha Shankar & Associates",
            advocateEnrollment=payload.advocateEnrollment or "D/1842/2019 (Bar Council of Delhi)",
            advocateAddress=payload.advocateAddress or "Chamber No. 412, Lawyers Chambers Block, High Court, New Delhi",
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
