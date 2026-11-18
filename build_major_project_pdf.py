"""
VerdictIQ Major Project PDF Generator.
Builds a publication-quality 14-page academic project report compliant with:
- Academic Year 2026-2027 Major Project criteria
- 10 required academic sections
- Exact designated color palette (#ffdbdb, #ffcea5, #fff9d4, #d2fafd, #c9ffc7)
- Running header: "Major project 2027" and "VerdictIQ"
- Running footer: "Prepared by Partha Shankar" and "Page X of Y"
- Strict page budgeting (<= 15 pages)
- High-reliability native vector diagrams (Use Case, Class, Sequence, ER, Flowchart)
"""

import os
import sys
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.graphics.shapes import Drawing, Rect, String, Line, Group, Polygon, Circle

# ── Color Palette Definitions ─────────────────────────────────── #
C_PINK   = colors.HexColor("#ffdbdb")  # (255, 219, 219)
C_PEACH  = colors.HexColor("#ffcea5")  # (255, 206, 165)
C_YELLOW = colors.HexColor("#fff9d4")  # (255, 249, 212)
C_CYAN   = colors.HexColor("#d2fafd")  # (210, 250, 253)
C_GREEN  = colors.HexColor("#c9ffc7")  # (201, 255, 199)

# Supporting neutrals
C_DARK   = colors.HexColor("#0f172a")  # Deep slate
C_TEXT   = colors.HexColor("#1e293b")  # Body text
C_MUTED  = colors.HexColor("#64748b")  # Muted captions
C_BORDER = colors.HexColor("#cbd5e1")  # Border lines
C_WHITE  = colors.HexColor("#ffffff")


class NumberedCanvas(canvas.Canvas):
    """Two-pass canvas to accurately calculate total page count and draw headers/footers."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, total_pages):
        self.saveState()
        
        # Header on pages > 1 for academic neatness (Cover page is standalone)
        if self._pageNumber > 1:
            # Header top line and text
            self.setFont("Helvetica-Bold", 8)
            self.setFillColor(C_MUTED)
            self.drawString(40, 808, "Major project 2027")
            self.setFont("Helvetica-Bold", 8)
            self.setFillColor(C_DARK)
            self.drawRightString(555, 808, "VerdictIQ")
            
            # Subtle header accent rule
            self.setStrokeColor(C_CYAN)
            self.setLineWidth(1.5)
            self.line(40, 800, 555, 800)
            self.setStrokeColor(C_PEACH)
            self.setLineWidth(1.5)
            self.line(200, 800, 350, 800)

        # Footer on all pages
        self.setStrokeColor(C_BORDER)
        self.setLineWidth(0.75)
        self.line(40, 36, 555, 36)

        self.setFont("Helvetica", 8)
        self.setFillColor(C_MUTED)
        self.drawString(40, 24, "Prepared by Partha Shankar")
        self.setFont("Helvetica-Bold", 8)
        self.setFillColor(C_TEXT)
        self.drawRightString(555, 24, f"Page {self._pageNumber} of {total_pages}")
        
        self.restoreState()


def get_styles():
    """Build typography hierarchy for clean, minimalist presentation."""
    sheet = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "CoverTitle",
        parent=sheet["Normal"],
        fontName="Helvetica-Bold",
        fontSize=20,
        leading=25,
        textColor=C_DARK,
        alignment=1,  # Center
    )

    subtitle_style = ParagraphStyle(
        "CoverSubtitle",
        parent=sheet["Normal"],
        fontName="Helvetica",
        fontSize=11,
        leading=16,
        textColor=C_MUTED,
        alignment=1,
    )

    h1_style = ParagraphStyle(
        "Heading1_Custom",
        parent=sheet["Normal"],
        fontName="Helvetica-Bold",
        fontSize=13,
        leading=17,
        textColor=C_DARK,
        spaceAfter=5,
    )

    h2_style = ParagraphStyle(
        "Heading2_Custom",
        parent=sheet["Normal"],
        fontName="Helvetica-Bold",
        fontSize=10.5,
        leading=14.5,
        textColor=C_DARK,
        spaceBefore=4,
        spaceAfter=3,
    )

    body_style = ParagraphStyle(
        "Body_Custom",
        parent=sheet["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=12.2,
        textColor=C_TEXT,
        spaceAfter=4,
    )

    bullet_style = ParagraphStyle(
        "Bullet_Custom",
        parent=sheet["Normal"],
        fontName="Helvetica",
        fontSize=8.2,
        leading=11.5,
        textColor=C_TEXT,
        leftIndent=12,
        firstLineIndent=-8,
        spaceAfter=2,
    )

    callout_style = ParagraphStyle(
        "Callout_Custom",
        parent=sheet["Normal"],
        fontName="Helvetica-Oblique",
        fontSize=8.2,
        leading=11.8,
        textColor=C_TEXT,
    )

    table_header_style = ParagraphStyle(
        "TableHeader",
        parent=sheet["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=10,
        textColor=C_DARK,
        alignment=1,
    )

    table_cell_style = ParagraphStyle(
        "TableCell",
        parent=sheet["Normal"],
        fontName="Helvetica",
        fontSize=7.5,
        leading=9.8,
        textColor=C_TEXT,
    )

    code_style = ParagraphStyle(
        "Code_Custom",
        parent=sheet["Normal"],
        fontName="Courier",
        fontSize=7.2,
        leading=9.2,
        textColor=C_DARK,
    )

    return {
        "title": title_style,
        "subtitle": subtitle_style,
        "h1": h1_style,
        "h2": h2_style,
        "body": body_style,
        "bullet": bullet_style,
        "callout": callout_style,
        "th": table_header_style,
        "td": table_cell_style,
        "code": code_style,
    }


def make_header_banner(title_text, chapter_num, styles, bg_color=C_CYAN):
    """Render a minimalist chapter header badge using the assigned palette."""
    p_text = f"<b>CHAPTER {chapter_num}</b>  |  {title_text.upper()}"
    p = Paragraph(p_text, styles["h1"])
    t = Table([[p]], colWidths=[515])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg_color),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("BOX", (0, 0), (-1, -1), 0.5, C_BORDER),
    ]))
    return t


def make_callout(text, styles, bg_color=C_YELLOW):
    """Render an informational callout box with soft background."""
    p = Paragraph(text, styles["callout"])
    t = Table([[p]], colWidths=[515])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg_color),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("BOX", (0, 0), (-1, -1), 0.5, C_BORDER),
    ]))
    return t


# ── Native Vector Diagram Generators ──────────────────────────── #

def draw_use_case_diagram():
    """Generate crisp, vector-based Use Case Model diagram for Chapter 7."""
    d = Drawing(515, 230)
    
    # Background boundary box for System Boundary (VerdictIQ)
    d.add(Rect(140, 10, 360, 210, fillColor=C_WHITE, strokeColor=C_BORDER, strokeWidth=1, rx=5, ry=5))
    d.add(Rect(140, 195, 360, 25, fillColor=C_CYAN, strokeColor=C_BORDER, strokeWidth=1, rx=5, ry=5))
    d.add(String(320, 202, "System Boundary: VerdictIQ Platform", fontName="Helvetica-Bold", fontSize=9, textAnchor="middle", fillColor=C_DARK))

    # Left Actor: Advocate / Legal Researcher
    d.add(Circle(60, 160, 12, fillColor=C_PEACH, strokeColor=C_DARK, strokeWidth=1.2))  # Head
    d.add(Line(60, 148, 60, 105, strokeColor=C_DARK, strokeWidth=1.5))                 # Body
    d.add(Line(35, 130, 85, 130, strokeColor=C_DARK, strokeWidth=1.5))                 # Arms
    d.add(Line(60, 105, 42, 75, strokeColor=C_DARK, strokeWidth=1.5))                  # Left Leg
    d.add(Line(60, 105, 78, 75, strokeColor=C_DARK, strokeWidth=1.5))                  # Right Leg
    d.add(String(60, 58, "Advocate / Researcher", fontName="Helvetica-Bold", fontSize=8, textAnchor="middle", fillColor=C_DARK))
    d.add(String(60, 48, "(Primary User)", fontName="Helvetica", fontSize=7, textAnchor="middle", fillColor=C_MUTED))

    # Right Actor 1: Indian Kanoon API
    d.add(Rect(415, 140, 80, 40, fillColor=C_YELLOW, strokeColor=C_DARK, strokeWidth=1, rx=3, ry=3))
    d.add(String(455, 164, "<<Service>>", fontName="Helvetica-Oblique", fontSize=6.5, textAnchor="middle", fillColor=C_MUTED))
    d.add(String(455, 152, "Indian Kanoon API", fontName="Helvetica-Bold", fontSize=7.5, textAnchor="middle", fillColor=C_DARK))

    # Right Actor 2: Groq Cloud Llama 3.3
    d.add(Rect(415, 45, 80, 40, fillColor=C_PINK, strokeColor=C_DARK, strokeWidth=1, rx=3, ry=3))
    d.add(String(455, 69, "<<AI Engine>>", fontName="Helvetica-Oblique", fontSize=6.5, textAnchor="middle", fillColor=C_MUTED))
    d.add(String(455, 57, "Groq Llama 3.3", fontName="Helvetica-Bold", fontSize=7.5, textAnchor="middle", fillColor=C_DARK))

    # Use Case Ovals inside system boundary
    ucs = [
        (160, 165, "UC-01: Ingest Case Facts / Upload PDF", C_GREEN),
        (160, 135, "UC-02: Extract Legal Issues & Statutes", C_YELLOW),
        (160, 105, "UC-03: Retrieve & Rerank Precedents", C_CYAN),
        (160, 75, "UC-04: View 5D Similarity Heatmap", C_PEACH),
        (160, 45, "UC-05: Grounded Precedent RAG Chat", C_PINK),
        (160, 15, "UC-06: Generate Court Submissions & Prayer", C_GREEN),
    ]

    for x, y, title, bg in ucs:
        d.add(Rect(x, y, 220, 22, fillColor=bg, strokeColor=C_DARK, strokeWidth=0.8, rx=11, ry=11))
        d.add(String(x + 110, y + 7, title, fontName="Helvetica-Bold", fontSize=7.2, textAnchor="middle", fillColor=C_DARK))
        # Association line from Advocate
        d.add(Line(85, 130, x, y + 11, strokeColor=C_BORDER, strokeWidth=0.8))

    # Association lines to external services
    d.add(Line(380, 116, 415, 155, strokeColor=C_MUTED, strokeWidth=1))  # Kanoon to UC-03
    d.add(Line(380, 146, 415, 75, strokeColor=C_MUTED, strokeWidth=1))   # Groq to UC-02
    d.add(Line(380, 56, 415, 65, strokeColor=C_MUTED, strokeWidth=1))    # Groq to UC-05
    d.add(Line(380, 26, 415, 55, strokeColor=C_MUTED, strokeWidth=1))    # Groq to UC-06

    return d


def draw_class_diagram():
    """Generate crisp, vector-based Class Diagram for Chapter 8.1."""
    d = Drawing(515, 280)
    
    # Class 1: ResearchSession (Aggregate Root)
    d.add(Rect(20, 145, 175, 125, fillColor=C_WHITE, strokeColor=C_DARK, strokeWidth=1, rx=3, ry=3))
    d.add(Rect(20, 245, 175, 25, fillColor=C_CYAN, strokeColor=C_DARK, strokeWidth=1, rx=3, ry=3))
    d.add(String(107, 253, "ResearchSession", fontName="Helvetica-Bold", fontSize=8.5, textAnchor="middle"))
    d.add(String(25, 233, "- id: String (UUID) [PK]", fontName="Courier", fontSize=6.8))
    d.add(String(25, 222, "- user_id: String [FK]", fontName="Courier", fontSize=6.8))
    d.add(String(25, 211, "- title: String(500)", fontName="Courier", fontSize=6.8))
    d.add(String(25, 200, "- status: ResearchStatus", fontName="Courier", fontSize=6.8))
    d.add(String(25, 189, "- case_facts: Text", fontName="Courier", fontSize=6.8))
    d.add(String(25, 178, "- ai_analysis_json: Text", fontName="Courier", fontSize=6.8))
    d.add(String(25, 167, "- judgment_count: Integer", fontName="Courier", fontSize=6.8))
    d.add(Line(20, 162, 195, 162, strokeColor=C_BORDER, strokeWidth=0.8))
    d.add(String(25, 151, "+ to_dict() : Dict", fontName="Courier-Bold", fontSize=6.8))

    # Class 2: Judgment
    d.add(Rect(225, 145, 170, 125, fillColor=C_WHITE, strokeColor=C_DARK, strokeWidth=1, rx=3, ry=3))
    d.add(Rect(225, 245, 170, 25, fillColor=C_GREEN, strokeColor=C_DARK, strokeWidth=1, rx=3, ry=3))
    d.add(String(310, 253, "Judgment", fontName="Helvetica-Bold", fontSize=8.5, textAnchor="middle"))
    d.add(String(230, 233, "- id: String (UUID) [PK]", fontName="Courier", fontSize=6.8))
    d.add(String(230, 222, "- session_id: String [FK]", fontName="Courier", fontSize=6.8))
    d.add(String(230, 211, "- kanoon_id: String", fontName="Courier", fontSize=6.8))
    d.add(String(230, 200, "- court: String", fontName="Courier", fontSize=6.8))
    d.add(String(230, 189, "- similarity_score: Float", fontName="Courier", fontSize=6.8))
    d.add(String(230, 178, "- ratio_decidendi: Text", fontName="Courier", fontSize=6.8))
    d.add(String(230, 167, "- why_it_matches: Text", fontName="Courier", fontSize=6.8))
    d.add(Line(225, 162, 395, 162, strokeColor=C_BORDER, strokeWidth=0.8))
    d.add(String(230, 151, "+ to_dict() : Dict", fontName="Courier-Bold", fontSize=6.8))

    # Relationship ResearchSession -> Judgment (1 to many)
    d.add(Line(195, 210, 225, 210, strokeColor=C_DARK, strokeWidth=1.2))
    d.add(String(200, 214, "1", fontName="Helvetica-Bold", fontSize=7))
    d.add(String(217, 214, "*", fontName="Helvetica-Bold", fontSize=8))

    # Class 3: UploadedDocument
    d.add(Rect(20, 10, 175, 105, fillColor=C_WHITE, strokeColor=C_DARK, strokeWidth=1, rx=3, ry=3))
    d.add(Rect(20, 90, 175, 25, fillColor=C_PEACH, strokeColor=C_DARK, strokeWidth=1, rx=3, ry=3))
    d.add(String(107, 98, "UploadedDocument", fontName="Helvetica-Bold", fontSize=8.5, textAnchor="middle"))
    d.add(String(25, 78, "- id: String [PK]", fontName="Courier", fontSize=6.8))
    d.add(String(25, 67, "- session_id: String [FK]", fontName="Courier", fontSize=6.8))
    d.add(String(25, 56, "- file_name: String", fontName="Courier", fontSize=6.8))
    d.add(String(25, 45, "- storage_key: String (R2)", fontName="Courier", fontSize=6.8))
    d.add(String(25, 34, "- extracted_text: Text", fontName="Courier", fontSize=6.8))
    d.add(Line(20, 29, 195, 29, strokeColor=C_BORDER, strokeWidth=0.8))
    d.add(String(25, 18, "+ extract_text() : String", fontName="Courier-Bold", fontSize=6.8))

    # Relationship ResearchSession -> UploadedDocument (1 to 0..1)
    d.add(Line(107, 145, 107, 115, strokeColor=C_DARK, strokeWidth=1.2))
    d.add(String(112, 135, "1", fontName="Helvetica-Bold", fontSize=7))
    d.add(String(112, 120, "0..1", fontName="Helvetica-Bold", fontSize=7))

    # Class 4: LegalIntelligenceService
    d.add(Rect(225, 10, 275, 105, fillColor=C_WHITE, strokeColor=C_DARK, strokeWidth=1, rx=3, ry=3))
    d.add(Rect(225, 90, 275, 25, fillColor=C_YELLOW, strokeColor=C_DARK, strokeWidth=1, rx=3, ry=3))
    d.add(String(362, 98, "LegalIntelligenceService", fontName="Helvetica-Bold", fontSize=8.5, textAnchor="middle"))
    d.add(String(230, 78, "- ai_provider: AIProvider (Groq)", fontName="Courier", fontSize=6.8))
    d.add(Line(225, 72, 500, 72, strokeColor=C_BORDER, strokeWidth=0.8))
    d.add(String(230, 60, "+ generate_court_memo(session, court, party): Dict", fontName="Courier-Bold", fontSize=6.5))
    d.add(String(230, 48, "+ compute_similarity_matrix(session): Dict", fontName="Courier-Bold", fontSize=6.5))
    d.add(String(230, 36, "+ chat_with_precedents(session, msg, hist): Dict", fontName="Courier-Bold", fontSize=6.5))
    d.add(String(230, 24, "+ execute_jurisconsult(msg, hist, session): Dict", fontName="Courier-Bold", fontSize=6.5))

    # Class 5: User Box (Top Right)
    d.add(Rect(415, 155, 85, 115, fillColor=C_WHITE, strokeColor=C_DARK, strokeWidth=1, rx=3, ry=3))
    d.add(Rect(415, 245, 85, 25, fillColor=C_PINK, strokeColor=C_DARK, strokeWidth=1, rx=3, ry=3))
    d.add(String(457, 253, "User", fontName="Helvetica-Bold", fontSize=8.5, textAnchor="middle"))
    d.add(String(420, 233, "- id: UUID", fontName="Courier", fontSize=6.8))
    d.add(String(420, 222, "- email: Str", fontName="Courier", fontSize=6.8))
    d.add(String(420, 211, "- hash: Str", fontName="Courier", fontSize=6.8))
    d.add(String(420, 200, "- plan: Str", fontName="Courier", fontSize=6.8))

    return d


def draw_sequence_diagram():
    """Generate crisp, vector-based Sequence Diagram for Chapter 8.1."""
    d = Drawing(515, 270)
    
    # 5 Lifelines: Advocate, FastAPI, Celery, Kanoon, Groq
    cols = [
        (45, "Advocate/UI", C_PEACH),
        (150, "FastAPI API", C_CYAN),
        (255, "Celery Worker", C_YELLOW),
        (365, "Kanoon API", C_GREEN),
        (465, "Groq AI LPU", C_PINK),
    ]

    for x, label, bg in cols:
        d.add(Rect(x - 38, 240, 76, 22, fillColor=bg, strokeColor=C_DARK, strokeWidth=1, rx=3, ry=3))
        d.add(String(x, 248, label, fontName="Helvetica-Bold", fontSize=7.5, textAnchor="middle"))
        # Lifeline dotted line
        d.add(Line(x, 240, x, 15, strokeColor=C_BORDER, strokeWidth=1, strokeDashArray=[2, 2]))

    # Step arrows & labels
    steps = [
        (225, 45, 150, "1. POST /api/research (case facts)", True),
        (205, 150, 45, "2. 201 Created (sessionId returned)", False),
        (185, 150, 255, "3. Dispatch task to Redis Queue", True),
        (165, 45, 150, "4. Connect SSE Stream: /events", True),
        (145, 255, 465, "5. Extract Issues & Search Query", True),
        (130, 465, 255, "6. Return Structured Legal Issues JSON", False),
        (115, 255, 150, "7. SSE Event: extracting (25%)", False),
        (100, 255, 365, "8. Execute Query: search(query, pagenum=0)", True),
        (85, 365, 255, "9. Return Candidate Precedent Docs", False),
        (70, 255, 465, "10. Score & Extract Ratio Decidendi", True),
        (55, 465, 255, "11. Judgments Summarized & Reranked", False),
        (40, 255, 150, "12. Persist to DB -> SSE: complete (100%)", False),
        (25, 150, 45, "13. Render Heatmap, Submissions & Chat", False),
    ]

    for y, x1, x2, msg, is_req in steps:
        # Arrow line
        d.add(Line(x1, y, x2, y, strokeColor=C_DARK, strokeWidth=0.9))
        # Arrowhead
        if x2 > x1:
            d.add(Polygon([x2, y, x2 - 5, y + 2.5, x2 - 5, y - 2.5], fillColor=C_DARK, strokeColor=C_DARK))
        else:
            d.add(Polygon([x2, y, x2 + 5, y + 2.5, x2 + 5, y - 2.5], fillColor=C_DARK, strokeColor=C_DARK))
        # Text label above line
        mid_x = (x1 + x2) / 2
        d.add(String(mid_x, y + 3, msg, fontName="Helvetica", fontSize=6.2, textAnchor="middle", fillColor=C_DARK))

    return d


def draw_er_diagram():
    """Generate crisp, vector-based Entity-Relationship Diagram for Chapter 8.1."""
    d = Drawing(515, 270)
    
    def draw_entity(x, y, w, h, name, fields, bg):
        d.add(Rect(x, y, w, h, fillColor=C_WHITE, strokeColor=C_DARK, strokeWidth=1, rx=3, ry=3))
        d.add(Rect(x, y + h - 18, w, 18, fillColor=bg, strokeColor=C_DARK, strokeWidth=1, rx=3, ry=3))
        d.add(String(x + w / 2, y + h - 12, name, fontName="Helvetica-Bold", fontSize=7.5, textAnchor="middle"))
        cur_y = y + h - 28
        for f in fields:
            d.add(String(x + 5, cur_y, f, fontName="Courier", fontSize=6.2))
            cur_y -= 9.5

    # Entity 1: users
    draw_entity(15, 150, 140, 110, "USERS", [
        "PK id: VARCHAR(36)",
        "   email: VARCHAR(255) UQ",
        "   password_hash: VARCHAR",
        "   first_name: VARCHAR",
        "   practice_area: VARCHAR",
        "   plan: VARCHAR(50)",
        "   created_at: DATETIME",
    ], C_PINK)

    # Entity 2: research_sessions
    draw_entity(185, 150, 150, 110, "RESEARCH_SESSIONS", [
        "PK id: VARCHAR(36)",
        "FK user_id: VARCHAR(36)",
        "   title: VARCHAR(500)",
        "   status: VARCHAR(50)",
        "   case_facts: TEXT",
        "   ai_analysis_json: TEXT",
        "   judgment_count: INT",
        "   created_at: DATETIME",
    ], C_CYAN)

    # Entity 3: uploaded_documents
    draw_entity(365, 150, 135, 110, "UPLOADED_DOCUMENTS", [
        "PK id: VARCHAR(36)",
        "FK session_id: VARCHAR UQ",
        "   file_name: VARCHAR(500)",
        "   file_size: INTEGER",
        "   storage_key: VARCHAR",
        "   extracted_text: TEXT",
        "   created_at: DATETIME",
    ], C_PEACH)

    # Entity 4: api_call_logs
    draw_entity(15, 15, 140, 110, "API_CALL_LOGS", [
        "PK id: VARCHAR(36)",
        "   provider: VARCHAR(50)",
        "   call_type: VARCHAR(100)",
        "   status: VARCHAR(20)",
        "   latency_ms: REAL",
        "   total_tokens: INTEGER",
        "FK session_id: VARCHAR",
    ], C_YELLOW)

    # Entity 5: judgments
    draw_entity(185, 15, 150, 110, "JUDGMENTS", [
        "PK id: VARCHAR(36)",
        "FK session_id: VARCHAR(36)",
        "   kanoon_id: VARCHAR(100)",
        "   court: VARCHAR(300)",
        "   similarity_score: REAL",
        "   ratio_decidendi: TEXT",
        "   why_it_matches: TEXT",
        "   citation: VARCHAR(500)",
    ], C_GREEN)

    # Entity 6: bookmarks
    draw_entity(365, 15, 135, 110, "BOOKMARKS", [
        "PK id: VARCHAR(36)",
        "FK user_id: VARCHAR(36)",
        "FK session_id: VARCHAR(36)",
        "FK judgment_id: VARCHAR",
        "   note: TEXT",
        "   collection: VARCHAR(200)",
        "   created_at: DATETIME",
    ], C_PEACH)

    # Connecting relationship lines
    # users -> research_sessions
    d.add(Line(155, 205, 185, 205, strokeColor=C_DARK, strokeWidth=1))
    d.add(String(158, 210, "1", fontName="Helvetica-Bold", fontSize=7))
    d.add(String(178, 210, "*", fontName="Helvetica-Bold", fontSize=8))

    # research_sessions -> uploaded_documents
    d.add(Line(335, 205, 365, 205, strokeColor=C_DARK, strokeWidth=1))
    d.add(String(338, 210, "1", fontName="Helvetica-Bold", fontSize=7))
    d.add(String(355, 210, "1", fontName="Helvetica-Bold", fontSize=7))

    # research_sessions -> judgments
    d.add(Line(260, 150, 260, 125, strokeColor=C_DARK, strokeWidth=1))
    d.add(String(264, 140, "1", fontName="Helvetica-Bold", fontSize=7))
    d.add(String(264, 130, "*", fontName="Helvetica-Bold", fontSize=8))

    # judgments -> bookmarks
    d.add(Line(335, 70, 365, 70, strokeColor=C_DARK, strokeWidth=1))
    d.add(String(338, 75, "1", fontName="Helvetica-Bold", fontSize=7))
    d.add(String(355, 75, "*", fontName="Helvetica-Bold", fontSize=8))

    return d


def draw_flowchart():
    """Generate crisp, vector-based Low-Level Process Flowchart for Chapter 8.2."""
    d = Drawing(515, 280)
    
    # Process blocks in vertical flow
    flow_steps = [
        (257, 260, 140, 20, "Start: User Inputs Facts / PDF", C_GREEN, "rect"),
        (257, 225, 160, 20, "Fact Sanitization & Input Check", C_WHITE, "rect"),
        (257, 190, 180, 22, "Stage 1-2: AI Issue & Statute Mining", C_YELLOW, "rect"),
        (257, 155, 180, 20, "Stage 3: Multi-Pass Query Generator", C_WHITE, "rect"),
        (257, 120, 190, 22, "Stage 4: Kanoon Precedent Harvesting", C_CYAN, "rect"),
        (257, 85, 200, 22, "Stage 5: Authority Reranker (WLPI)", C_PEACH, "rect"),
        (257, 50, 210, 22, "Stage 6: Ratio Decidendi Extraction", C_PINK, "rect"),
        (257, 15, 220, 20, "End: DB Persist & Interactive UI Ready", C_GREEN, "rect"),
    ]

    for cx, cy, w, h, text, bg, shape in flow_steps:
        x = cx - w / 2
        y = cy - h / 2
        rx = 10 if "Start" in text or "End" in text else 3
        d.add(Rect(x, y, w, h, fillColor=bg, strokeColor=C_DARK, strokeWidth=1, rx=rx, ry=rx))
        d.add(String(cx, cy - 3, text, fontName="Helvetica-Bold", fontSize=7.2, textAnchor="middle", fillColor=C_DARK))

    # Vertical connecting arrows
    arrow_ys = [(250, 235), (215, 201), (179, 165), (145, 131), (109, 96), (74, 61), (39, 25)]
    for y1, y2 in arrow_ys:
        d.add(Line(257, y1, 257, y2, strokeColor=C_DARK, strokeWidth=1))
        d.add(Polygon([257, y2, 254, y2 + 4, 260, y2 + 4], fillColor=C_DARK, strokeColor=C_DARK))

    # Side callout boxes explaining parallel cognitive tasks
    # Left Callout: 5D Heatmap
    d.add(Rect(15, 75, 130, 45, fillColor=C_CYAN, strokeColor=C_BORDER, strokeWidth=1, rx=3, ry=3))
    d.add(String(80, 105, "Parallel XAI Pipeline", fontName="Helvetica-Bold", fontSize=7, textAnchor="middle"))
    d.add(String(80, 93, "5D Explainable Matrix", fontName="Helvetica-Bold", fontSize=6.8, textAnchor="middle", fillColor=C_DARK))
    d.add(String(80, 82, "Factual, Statutory, Ratio...", fontName="Helvetica", fontSize=6, textAnchor="middle", fillColor=C_MUTED))
    d.add(Line(145, 95, 157, 95, strokeColor=C_MUTED, strokeWidth=1, strokeDashArray=[2, 2]))

    # Right Callout: Court Submissions
    d.add(Rect(370, 75, 130, 45, fillColor=C_PEACH, strokeColor=C_BORDER, strokeWidth=1, rx=3, ry=3))
    d.add(String(435, 105, "Court Drafting Pipeline", fontName="Helvetica-Bold", fontSize=7, textAnchor="middle"))
    d.add(String(435, 93, "High Court Submissions", fontName="Helvetica-Bold", fontSize=6.8, textAnchor="middle", fillColor=C_DARK))
    d.add(String(435, 82, "Synopsis, Dates, Prayer...", fontName="Helvetica", fontSize=6, textAnchor="middle", fillColor=C_MUTED))
    d.add(Line(357, 95, 370, 95, strokeColor=C_MUTED, strokeWidth=1, strokeDashArray=[2, 2]))

    return d


# ── Story Content Builder ─────────────────────────────────────── #

def build_pdf_report(target_pdf_path):
    """Compile the entire 14-page major project academic dossier into PDF."""
    os.makedirs(os.path.dirname(os.path.abspath(target_pdf_path)), exist_ok=True)

    doc = SimpleDocTemplate(
        target_pdf_path,
        pagesize=A4,
        leftMargin=40,
        rightMargin=40,
        topMargin=45,
        bottomMargin=45,
    )

    styles = get_styles()
    story = []

    # ──────────────────────────────────────────────────────────── #
    # PAGE 1: TITLE PAGE
    # ──────────────────────────────────────────────────────────── #
    story.append(Spacer(1, 25))
    
    # Outer decorative header box
    title_box_data = [
        [Paragraph("<font size=10 color='#64748b'><b>A CAPSTONE ENGINEERING PROJECT REPORT</b></font>", styles["subtitle"])],
        [Spacer(1, 10)],
        [Paragraph("<b>VerdictIQ</b>", styles["title"])],
        [Spacer(1, 6)],
        [Paragraph(
            "<b>AI-Powered Legal Precedent Retrieval, Ratio Decidendi Extraction,<br/>and Jurisprudential Analysis System for Indian Law</b>",
            styles["subtitle"]
        )],
    ]
    t_title = Table(title_box_data, colWidths=[515])
    t_title.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), C_CYAN),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("TOPPADDING", (0, 0), (-1, -1), 18),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 18),
        ("BOX", (0, 0), (-1, -1), 1.2, C_PEACH),
    ]))
    story.append(t_title)

    story.append(Spacer(1, 20))
    story.append(Paragraph(
        "<i>Submitted in partial fulfillment of the requirements for the award of the degree of</i>",
        styles["subtitle"]
    ))
    story.append(Spacer(1, 4))
    story.append(Paragraph("<b>BACHELOR OF ENGINEERING IN COMPUTER SCIENCE & ENGINEERING</b>", styles["title"]))

    story.append(Spacer(1, 25))

    # Authors & Guide Table
    meta_table_data = [
        [
            Paragraph("<b>SUBMITTED BY:</b>", styles["h2"]),
            Paragraph("<b>UNDER THE GUIDANCE OF:</b>", styles["h2"]),
        ],
        [
            Paragraph(
                "<b>1. Partha Shankar</b><br/>"
                "Team Lead & AI Systems Engineer<br/>"
                "USN: <b>1MS23CS001</b><br/><br/>"
                "<b>2. [Team Member 2]</b> (USN: 1MS23CS002)<br/>"
                "<b>3. [Team Member 3]</b> (USN: 1MS23CS003)<br/>"
                "<b>4. [Team Member 4]</b> (USN: 1MS23CS004)",
                styles["body"]
            ),
            Paragraph(
                "<b>Dr. [Internal Guide Name], Ph.D.</b><br/>"
                "Professor & Research Advisor<br/>"
                "Department of Computer Science & Engineering<br/><br/>"
                "<b>Domain Specialization:</b><br/>"
                "Natural Language Processing, Legal Information<br/>"
                "Retrieval, & Explainable AI Systems",
                styles["body"]
            ),
        ],
    ]
    t_meta = Table(meta_table_data, colWidths=[255, 260])
    t_meta.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), C_WHITE),
        ("BACKGROUND", (1, 0), (1, -1), C_WHITE),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("BOX", (0, 0), (0, -1), 0.8, C_BORDER),
        ("BOX", (1, 0), (1, -1), 0.8, C_BORDER),
    ]))
    story.append(t_meta)

    story.append(Spacer(1, 35))

    # Department & College Banner
    dept_box_data = [
        [Paragraph("<b>DEPARTMENT OF COMPUTER SCIENCE AND ENGINEERING</b>", styles["h2"])],
        [Paragraph("[COLLEGE OF ENGINEERING / INSTITUTE OF TECHNOLOGY]", styles["body"])],
        [Paragraph("[AFFILIATED UNIVERSITY / AUTONOMOUS CAMPUS, CITY, STATE]", styles["subtitle"])],
        [Paragraph("<b>ACADEMIC YEAR: 2026 - 2027</b>", styles["h2"])],
    ]
    t_dept = Table(dept_box_data, colWidths=[515])
    t_dept.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), C_YELLOW),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("BOX", (0, 0), (-1, -1), 0.8, C_BORDER),
    ]))
    story.append(t_dept)

    story.append(PageBreak())  # Ends Page 1

    # ──────────────────────────────────────────────────────────── #
    # PAGE 2: CHAPTER 2 — ABSTRACT
    # ──────────────────────────────────────────────────────────── #
    story.append(make_header_banner("Abstract & Executive Highlights", "2", styles, C_CYAN))
    story.append(Spacer(1, 8))

    story.append(Paragraph("<b>2.1 Brief Overview of the Project</b>", styles["h2"]))
    story.append(Paragraph(
        "<b>VerdictIQ</b> is an advanced artificial intelligence engineering platform designed to resolve one of the most "
        "intractable bottlenecks in common law legal research: finding binding judicial precedents and extracting "
        "actionable <i>Ratio Decidendi</i> from unstructured legal opinions. Developed as a major engineering capstone, "
        "VerdictIQ ingests factual narratives written in plain English, semantically identifies underlying statutory disputes, "
        "harvests verified judgments from the Indian Kanoon API, reranks authorities using constitutional hierarchy, and "
        "presents multidimensional explainability metrics alongside ready-to-file court submissions.",
        styles["body"]
    ))

    story.append(Paragraph("<b>2.2 Problem Being Solved</b>", styles["h2"]))
    story.append(Paragraph(
        "India's judicial repositories contain over 50 million cases. Litigators and law clerks currently spend between "
        "6 to 8 hours per matter performing manual Boolean keyword searches. Traditional search engines fail when practitioners "
        "do not guess exact archaic phraseology. Furthermore, generic large language models (LLMs) cannot be trusted in legal "
        "practice because they frequently hallucinate imaginary citations, creating severe professional liability.",
        styles["body"]
    ))

    story.append(Paragraph("<b>2.3 Proposed Solution</b>", styles["h2"]))
    story.append(Paragraph(
        "VerdictIQ introduces a robust, multi-tiered pipeline that bridges factual intake to court-ready drafting:",
        styles["body"]
    ))
    story.append(Paragraph("- <b>Automated Fact-to-Issue Mining</b>: Uses Groq Llama 3.3 70B to decompose raw facts into governing acts, sections, and search intents.", styles["bullet"]))
    story.append(Paragraph("- <b>Authority-Aware Reranker (WLPI)</b>: Scores precedents by combining semantic overlap with constitutional court hierarchy (Supreme Court Constitution Bench > Division Bench > High Courts).", styles["bullet"]))
    story.append(Paragraph("- <b>Explainable 5D Similarity Heatmap</b>: Decomposes overall similarity into Factual, Statutory, Procedural, Relief, and Ratio scores.", styles["bullet"]))
    story.append(Paragraph("- <b>Grounded Precedent RAG & JurisConsult AI</b>: Enforces strict boundary context to eliminate hallucinations while answering legal inquiries.", styles["bullet"]))
    story.append(Paragraph("- <b>Court-Ready Submissions Generator</b>: Automatically compiles research into formal Indian court format (Synopsis, Dates, Questions of Law, Submissions, Prayer).", styles["bullet"]))

    story.append(Paragraph("<b>2.4 Expected Outcomes & Metrics</b>", styles["h2"]))
    
    outcomes_table_data = [
        [Paragraph("<b>Metric / Dimension</b>", styles["th"]), Paragraph("<b>Conventional Manual Search</b>", styles["th"]), Paragraph("<b>VerdictIQ Engineering System</b>", styles["th"])],
        [Paragraph("Average Research Time", styles["td"]), Paragraph("6 to 8 Hours per case", styles["td"]), Paragraph("<b>< 30 Seconds</b> (Automated Pipeline)", styles["td"])],
        [Paragraph("Precedent Authority Scoring", styles["td"]), Paragraph("Opaque keyword frequency", styles["td"]), Paragraph("<b>Weighted Legal Precedent Index (WLPI)</b>", styles["td"])],
        [Paragraph("Explainability (XAI)", styles["td"]), Paragraph("None (Single opaque percentage)", styles["td"]), Paragraph("<b>5D Similarity Heatmap & Distinction Notes</b>", styles["td"])],
        [Paragraph("Citation Verifiability", styles["td"]), Paragraph("Manual verification required", styles["td"]), Paragraph("<b>100% Grounded</b> with clickable Kanoon links", styles["td"])],
        [Paragraph("Court Brief Drafting", styles["td"]), Paragraph("Hours of manual typing", styles["td"]), Paragraph("<b>Instant Submissions & Formal Prayer</b>", styles["td"])],
    ]
    t_outcomes = Table(outcomes_table_data, colWidths=[135, 175, 205])
    t_outcomes.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), C_YELLOW),
        ("GRID", (0, 0), (-1, -1), 0.5, C_BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
    ]))
    story.append(t_outcomes)

    story.append(Spacer(1, 8))
    story.append(make_callout(
        "<b>Core Research Principle:</b> Academic and engineering rigor prioritized over commercial monetization. "
        "The system focuses strictly on algorithmic accuracy, RAG boundary enforcement, and court citation graphs.",
        styles, C_GREEN
    ))

    story.append(PageBreak())  # Ends Page 2

    # ──────────────────────────────────────────────────────────── #
    # PAGE 3: CHAPTER 3 — INTRODUCTION
    # ──────────────────────────────────────────────────────────── #
    story.append(make_header_banner("Introduction & Domain Context", "3", styles, C_PEACH))
    story.append(Spacer(1, 8))

    story.append(Paragraph("<b>3.1 Background of the Legal Domain</b>", styles["h2"]))
    story.append(Paragraph(
        "The Indian judicial system is founded on English Common Law principles and the doctrine of precedent "
        "(<i>Stare Decisis</i>). Under <b>Article 141 of the Constitution of India</b>, the law declared by the Supreme Court of "
        "India is binding on all courts, tribunals, and authorities across the territory of India. Similarly, rulings delivered "
        "by state High Courts are binding upon all subordinate courts within that state and carry strong persuasive value across "
        "other High Courts. Consequently, in Indian litigation, disputes are won or lost based on whether an advocate can unearth "
        "and persuasively present past binding judicial authorities directly governing the questions of law raised.",
        styles["body"]
    ))

    story.append(Paragraph("<b>3.2 Current Scenario & The Pendency Crisis</b>", styles["h2"]))
    story.append(Paragraph(
        "According to National Judicial Data Grid (NJDG) statistics, the Indian judiciary grapples with an overwhelming "
        "backlog exceeding <b>5 Crore (50 million) pending cases</b>. Over 4.4 Crore cases pend in District Courts, while High "
        "Courts carry over 60 Lakh matters. Every month, constitutional courts deliver thousands of multi-page judgments. "
        "Judicial opinions in India are inherently unstructured: judges narrate factual histories, elaborate on witness credibility, "
        "quote statutory definitions, discuss obiter dicta (passing remarks), and ultimately pronounce the binding <i>Ratio Decidendi</i>. "
        "Currently, advocates must manually read hundreds of pages across disparate volumes of law reporters to determine whether a "
        "judgment is on point, distinguished, or overruled.",
        styles["body"]
    ))

    story.append(Paragraph("<b>3.3 Importance of the Problem</b>", styles["h2"]))
    story.append(Paragraph(
        "1. <b>Access to Justice & Legal Equality</b>: High-profile law firms maintain dedicated research teams and expensive commercial "
        "database subscriptions. Independent litigators, legal aid counsel, and young advocates lack these resources, creating systemic inequality.<br/>"
        "2. <b>Judicial Time Optimization</b>: Courts are frequently burdened with irrelevant or outdated authorities, resulting in avoidable adjournments.<br/>"
        "3. <b>Transition to New Criminal Laws</b>: The repeal of the Indian Penal Code (IPC), CrPC, and Evidence Act and the implementation "
        "of the <b>Bharatiya Nyaya Sanhita (BNS 2023)</b>, <b>Bharatiya Nagarik Suraksha Sanhita (BNSS 2023)</b>, and <b>Bharatiya Sakshya Adhiniyam (BSA 2023)</b> "
        "has created an unprecedented challenge: advocates must map decades of legacy jurisprudence to newly numbered statutory provisions.",
        styles["body"]
    ))

    story.append(Paragraph("<b>3.4 Need for the VerdictIQ Project</b>", styles["h2"]))
    story.append(Paragraph(
        "Existing commercial engines rely strictly on keyword matching, which suffers from severe vocabulary mismatch. "
        "Conversely, general LLMs (like ChatGPT or Gemini) lack domain boundaries and generate fictitious citations. "
        "VerdictIQ fulfills an urgent national engineering need: an intelligent system that safely extracts statutory issues from "
        "narratives, queries verified judicial repositories, reranks results using constitutional bench authority, transparently "
        "explains similarity across 5 dimensions, and formats arguments directly into court-ready pleadings.",
        styles["body"]
    ))

    story.append(Spacer(1, 6))
    story.append(make_callout(
        "<b>Architectural Foundation:</b> Built with FastAPI (Python 3.12+), React 19, Celery, Redis, and Groq Cloud LPU inference, "
        "VerdictIQ processes complex legal queries with sub-second token generation while strictly maintaining source citations.",
        styles, C_CYAN
    ))

    story.append(PageBreak())  # Ends Page 3

    # ──────────────────────────────────────────────────────────── #
    # PAGE 4: CHAPTER 4 — LITERATURE SURVEY
    # ──────────────────────────────────────────────────────────── #
    story.append(make_header_banner("Literature Survey & Existing Systems", "4", styles, C_YELLOW))
    story.append(Spacer(1, 8))

    story.append(Paragraph("<b>4.1 Academic Research Papers Reviewed</b>", styles["h2"]))
    
    lit_table_data = [
        [Paragraph("<b>Author(s) & Year</b>", styles["th"]), Paragraph("<b>Paper Title & Forum</b>", styles["th"]), Paragraph("<b>Key Contribution & Relevance to VerdictIQ</b>", styles["th"])],
        [
            Paragraph("Chalkidis et al.<br/>(2020)", styles["td"]),
            Paragraph("LEGAL-BERT: The Muppets straight out of Law School (ACL)", styles["td"]),
            Paragraph("Demonstrated that general transformers fail on legal text without domain pre-training. Informed VerdictIQ's few-shot senior advocate prompt conditioning.", styles["td"]),
        ],
        [
            Paragraph("Lewis et al.<br/>(2020)", styles["td"]),
            Paragraph("Retrieval-Augmented Generation for Knowledge Tasks (NeurIPS)", styles["td"]),
            Paragraph("Introduced RAG architecture combining retrieval with parametric generation. VerdictIQ adapts bounded RAG to prevent hallucinated case citations.", styles["td"]),
        ],
        [
            Paragraph("Bhattacharya et al.<br/>(IIT-KGP, 2019)", styles["td"]),
            Paragraph("Precedent Retrieval Approaches in Indian Legal Domain (SIGIR)", styles["td"]),
            Paragraph("Evaluated BM25 vs deep learning on Indian Kanoon data; highlighted that court authority and bench strength outweigh term frequency. Foundation of WLPI.", styles["td"]),
        ],
        [
            Paragraph("Branting et al.<br/>(2021)", styles["td"]),
            Paragraph("Scalable & Explainable Legal Attribute Evaluation (AI & Law)", styles["td"]),
            Paragraph("Showed that practitioners reject single cosine similarity scores. Directly inspired VerdictIQ's 5D Similarity Heatmap decomposition.", styles["td"]),
        ],
        [
            Paragraph("Joshi et al.<br/>(2023)", styles["td"]),
            Paragraph("Rhetorical Role Labeling in Indian Legal Judgments (IEEE TCSS)", styles["td"]),
            Paragraph("Modeled judgment segmentation into Facts, Arguments, and Ratio. Informed VerdictIQ's ratio extraction prompts.", styles["td"]),
        ],
    ]
    t_lit = Table(lit_table_data, colWidths=[95, 170, 250])
    t_lit.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), C_PINK),
        ("GRID", (0, 0), (-1, -1), 0.5, C_BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(t_lit)

    story.append(Spacer(1, 6))
    story.append(Paragraph("<b>4.2 Existing Systems in the Market</b>", styles["h2"]))
    story.append(Paragraph(
        "- <b>Indian Kanoon</b>: High-speed, comprehensive repository indexing millions of Indian court decisions. However, it is purely "
        "keyword-driven; it cannot interpret factual stories, cannot extract ratio decidendi, and provides no drafting capabilities.<br/>"
        "- <b>SCC Online & Manupatra</b>: Premier commercial subscription tools with expert editorial headnotes. However, access costs are "
        "prohibitive for young lawyers and students, query formulation requires complex Boolean syntax, and neither platform offers AI drafting.<br/>"
        "- <b>Harvey AI / CoCounsel</b>: Cutting-edge commercial legal AI systems deployed in US/UK corporate firms. They are closed-source, "
        "expensive, and lack tailored templates for Indian court procedures (such as Section 438 CrPC anticipatory bail or High Court writ submissions).",
        styles["body"]
    ))

    story.append(Paragraph("<b>4.3 Comparative Matrix of Existing Approaches</b>", styles["h2"]))
    
    comp_table_data = [
        [Paragraph("<b>Capability</b>", styles["th"]), Paragraph("<b>Indian Kanoon</b>", styles["th"]), Paragraph("<b>SCC Online / Manupatra</b>", styles["th"]), Paragraph("<b>VerdictIQ (Major Project)</b>", styles["th"])],
        [Paragraph("Input Format", styles["td"]), Paragraph("Keywords only", styles["td"]), Paragraph("Keywords & Boolean syntax", styles["td"]), Paragraph("<b>Natural English Facts or PDF Briefs</b>", styles["td"])],
        [Paragraph("Ratio Decidendi Mining", styles["td"]), Paragraph("Manual reading needed", styles["td"]), Paragraph("Static editorial headnotes", styles["td"]), Paragraph("<b>Automated Pinpoint Paragraph Extraction</b>", styles["td"])],
        [Paragraph("Precedent Authority Scoring", styles["td"]), Paragraph("Date / Lexical hits", styles["td"]), Paragraph("Manual bench strength filter", styles["td"]), Paragraph("<b>Weighted Legal Precedent Index (WLPI)</b>", styles["td"])],
        [Paragraph("Explainability Engine", styles["td"]), Paragraph("None", styles["td"]), Paragraph("None", styles["td"]), Paragraph("<b>5-Dimensional Similarity Heatmap</b>", styles["td"])],
        [Paragraph("Grounded Precedent RAG", styles["td"]), Paragraph("Unavailable", styles["td"]), Paragraph("Unavailable", styles["td"]), Paragraph("<b>Strict In-Session Bounded Dialogue</b>", styles["td"])],
        [Paragraph("Court Memo & Prayer Draft", styles["td"]), Paragraph("Unavailable", styles["td"]), Paragraph("Unavailable", styles["td"]), Paragraph("<b>Court-Ready Written Submissions</b>", styles["td"])],
    ]
    t_comp = Table(comp_table_data, colWidths=[135, 115, 125, 140])
    t_comp.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), C_CYAN),
        ("GRID", (0, 0), (-1, -1), 0.5, C_BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(t_comp)

    story.append(PageBreak())  # Ends Page 4

    # ──────────────────────────────────────────────────────────── #
    # PAGE 5: CHAPTER 5 — PROBLEM FORMULATION & OBJECTIVES
    # ──────────────────────────────────────────────────────────── #
    story.append(make_header_banner("Problem Formulation, Objectives & Scope", "5", styles, C_GREEN))
    story.append(Spacer(1, 8))

    story.append(Paragraph("<b>5.1 Formal Problem Statement</b>", styles["h2"]))
    story.append(Paragraph(
        "<i>\"To design, engineer, and validate an explainable, hallucination-resistant, and authority-aware legal intelligence platform "
        "that accepts unstructured factual narratives, extracts governing statutory issues under Indian law, retrieves authoritative "
        "precedents from judicial archives, scores candidate judgments using court hierarchy, provides transparent multidimensional similarity "
        "decompositions, and synthesizes court-ready written submissions compliant with Indian appellate practice.\"</i>",
        styles["body"]
    ))

    story.append(Paragraph("<b>5.2 Specific Engineering Objectives</b>", styles["h2"]))
    story.append(Paragraph("1. <b>Factual Ingestion & Issue Decomposition</b>: Develop an asynchronous processing pipeline capable of ingesting raw text or PDF petitions and producing structured JSON with case category, legal issues, acts, sections, and search intents.", styles["bullet"]))
    story.append(Paragraph("2. <b>Dynamic Multi-Perspective Query Formulation</b>: Formulate distinct Boolean and natural language search queries to query the Indian Kanoon API with rate-limiting compliance (30 req/min).", styles["bullet"]))
    story.append(Paragraph("3. <b>Authority-Aware Precedent Reranking</b>: Engineer a Weighted Legal Precedent Index (WLPI) combining dense semantic similarity with constitutional court hierarchy (Supreme Court Constitution Bench > Division Bench > High Courts).", styles["bullet"]))
    story.append(Paragraph("4. <b>Explainable 5-Dimensional Similarity Decomposition</b>: Replace opaque single-percentage scores with a 5D matrix evaluating Factual Alignment (25%), Statutory Alignment (25%), Procedural Posture (15%), Relief Congruence (15%), and Binding Ratio Applicability (20%).", styles["bullet"]))
    story.append(Paragraph("5. <b>Grounded Precedent RAG Chat & JurisConsult AI</b>: Implement multi-turn conversational dialogue strictly bounded to retrieved precedents to guarantee zero hallucinated citations, paired with an omnipresent legal copilot.", styles["bullet"]))
    story.append(Paragraph("6. <b>Court-Ready Written Submissions Synthesis</b>: Generate formal court briefs structured for the Supreme Court, High Courts, and Sessions Courts (Cause Title, Synopsis, List of Dates, Questions of Law, Submissions, Distinctions, Prayer).", styles["bullet"]))

    story.append(Paragraph("<b>5.3 Scope of the Project</b>", styles["h2"]))
    story.append(Paragraph(
        "- <b>Jurisdiction</b>: Indian Law, focusing on Supreme Court of India judgments and state High Court decisions.<br/>"
        "- <b>Statutory Domains</b>: Criminal Law (IPC, CrPC, BNS 2023, BNSS 2023), Constitutional Law (Articles 14, 19, 21, 32, 226), "
        "Civil Procedure Code 1908, Specific Relief Act, Arbitration and Conciliation Act 1996, and Negotiable Instruments Act.<br/>"
        "- <b>Target Beneficiaries</b>: Junior litigators, judicial law clerks, legal researchers, legal aid clinics, and law students.",
        styles["body"]
    ))

    story.append(Paragraph("<b>5.4 System Constraints & Non-Functional Requirements</b>", styles["h2"]))
    story.append(Paragraph(
        "- <b>API Rate Limits</b>: Indian Kanoon API limits consumption to 30 requests/minute. Mitigated using token-bucket rate limiting and async queuing.<br/>"
        "- <b>Token Window Optimization</b>: Indian judgments frequently exceed 100 pages. Mitigated using rhetorical chunking and pinpoint ratio extraction.<br/>"
        "- <b>Zero Data Retention</b>: User briefs and confidential case facts are processed in memory and never used for external model training.<br/>"
        "- <b>Zero Tolerance for Hallucinations</b>: Fabricated citations lead to contempt of court. All citations require strict verification.",
        styles["body"]
    ))

    story.append(Spacer(1, 6))
    story.append(make_callout(
        "<b>Academic Boundary Note:</b> VerdictIQ acts as an intelligent decision-support workbench. It augments and accelerates "
        "legal analysis but does not replace the professional judgment and ethical responsibility of the advocate.",
        styles, C_YELLOW
    ))

    story.append(PageBreak())  # Ends Page 5

    # ──────────────────────────────────────────────────────────── #
    # PAGE 6: CHAPTER 6 — METHODOLOGY & PLANNING
    # ──────────────────────────────────────────────────────────── #
    story.append(make_header_banner("Methodology & Planning of Work", "6", styles, C_CYAN))
    story.append(Spacer(1, 8))

    story.append(Paragraph("<b>6.1 Development Approach & Engineering Principles</b>", styles["h2"]))
    story.append(Paragraph(
        "The project adopted an <b>Agile, Test-Driven Iterative Methodology</b> with modular separation across client presentation, "
        "API orchestration, and background worker queues. Key principles include: (1) <b>Dual-Dialect Persistence</b> using SQLAlchemy 2.0 "
        "with PostgreSQL in production and SQLite in testing; (2) <b>Offline Broker Resilience</b> detecting unreachable Redis brokers and executing "
        "synchronously without hanging; and (3) <b>Strict Typing</b> across Python Pydantic v2 and TypeScript interfaces.",
        styles["body"]
    ))

    story.append(Paragraph("<b>6.2 Five Structured Project Phases</b>", styles["h2"]))
    story.append(Paragraph("- <b>Phase 1: Domain Modeling & Schema Architecture (Weeks 1-3)</b>: Modeled Indian court procedures, defined SQLAlchemy entities, and built JWT authentication.", styles["bullet"]))
    story.append(Paragraph("- <b>Phase 2: Ingestion & Kanoon Precedent Harvesting (Weeks 4-6)</b>: Built PDF parsing pipelines, integrated Indian Kanoon REST API, and built mock testing clients.", styles["bullet"]))
    story.append(Paragraph("- <b>Phase 3: Core Pipeline & Authority Reranking (Weeks 7-9)</b>: Integrated Groq Cloud AI with Llama 3.3 70B, formulated prompt templates, and built the WLPI scoring engine.", styles["bullet"]))
    story.append(Paragraph("- <b>Phase 4: 5D Heatmap, Grounded RAG & Court Memos (Weeks 10-12)</b>: Implemented the 5D similarity matrix, bounded RAG dialogue, JurisConsult AI, and court memo drafting.", styles["bullet"]))
    story.append(Paragraph("- <b>Phase 5: Verification, CI/CD & Deployment (Weeks 13-16)</b>: Executed 40+ unit/integration tests, optimized bundle sizes, and deployed to Render PaaS and Cloudflare Pages.", styles["bullet"]))

    story.append(Paragraph("<b>6.3 16-Week Project Milestone Gantt Chart</b>", styles["h2"]))
    
    gantt_table_data = [
        [Paragraph("<b>Major Engineering Task</b>", styles["th"]), Paragraph("<b>W1-4</b>", styles["th"]), Paragraph("<b>W5-8</b>", styles["th"]), Paragraph("<b>W9-12</b>", styles["th"]), Paragraph("<b>W13-16</b>", styles["th"]), Paragraph("<b>Status</b>", styles["th"])],
        [Paragraph("1. Requirements & Relational DB Modeling", styles["td"]), Paragraph("[####]", styles["td"]), Paragraph("", styles["td"]), Paragraph("", styles["td"]), Paragraph("", styles["td"]), Paragraph("Completed", styles["td"])],
        [Paragraph("2. Kanoon API Integration & Search Client", styles["td"]), Paragraph("[####]", styles["td"]), Paragraph("[####]", styles["td"]), Paragraph("", styles["td"]), Paragraph("", styles["td"]), Paragraph("Completed", styles["td"])],
        [Paragraph("3. Groq Llama 3.3 Pipeline & WLPI Reranker", styles["td"]), Paragraph("", styles["td"]), Paragraph("[####]", styles["td"]), Paragraph("[####]", styles["td"]), Paragraph("", styles["td"]), Paragraph("Completed", styles["td"])],
        [Paragraph("4. 5D Heatmap & Grounded RAG Chat", styles["td"]), Paragraph("", styles["td"]), Paragraph("", styles["td"]), Paragraph("[####]", styles["td"]), Paragraph("", styles["td"]), Paragraph("Completed", styles["td"])],
        [Paragraph("5. Court-Ready Written Submissions Generator", styles["td"]), Paragraph("", styles["td"]), Paragraph("", styles["td"]), Paragraph("[####]", styles["td"]), Paragraph("[####]", styles["td"]), Paragraph("Completed", styles["td"])],
        [Paragraph("6. React 19 Workbench & Cloud Deployment", styles["td"]), Paragraph("", styles["td"]), Paragraph("[####]", styles["td"]), Paragraph("[####]", styles["td"]), Paragraph("[####]", styles["td"]), Paragraph("Completed", styles["td"])],
    ]
    t_gantt = Table(gantt_table_data, colWidths=[195, 60, 60, 60, 60, 80])
    t_gantt.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), C_PEACH),
        ("GRID", (0, 0), (-1, -1), 0.5, C_BORDER),
        ("ALIGN", (1, 1), (-1, -1), "CENTER"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(t_gantt)

    story.append(Paragraph("<b>6.4 Production Technology Stack Inventory</b>", styles["h2"]))
    
    tech_table_data = [
        [Paragraph("<b>Component Layer</b>", styles["th"]), Paragraph("<b>Technology & Framework</b>", styles["th"]), Paragraph("<b>Specific Role in Architecture</b>", styles["th"])],
        [Paragraph("Frontend Workbench", styles["td"]), Paragraph("React 19, TypeScript, Vite 6, Tailwind CSS v4", styles["td"]), Paragraph("Advocate interface for case analysis, heatmap, and court brief generation.", styles["td"])],
        [Paragraph("Public Portal", styles["td"]), Paragraph("Astro v7, Tailwind CSS v4", styles["td"]), Paragraph("Academic documentation, research showcase, and system specifications.", styles["td"])],
        [Paragraph("API Gateway", styles["td"]), Paragraph("FastAPI, Pydantic v2, Python 3.12+", styles["td"]), Paragraph("High-speed REST API, Server-Sent Events (SSE), and session coordination.", styles["td"])],
        [Paragraph("Task Queue", styles["td"]), Paragraph("Celery 5.4, Redis 6.4", styles["td"]), Paragraph("Asynchronous 6-stage pipeline execution with offline broker fallback.", styles["td"])],
        [Paragraph("Cognitive Inference", styles["td"]), Paragraph("Groq Cloud AI (Llama 3.3 70B @ Temp 0.10)", styles["td"]), Paragraph("Legal issue extraction, court memo drafting, and grounded RAG dialogue.", styles["td"])],
        [Paragraph("Persistence & Storage", styles["td"]), Paragraph("PostgreSQL / SQLite via SQLAlchemy 2.0; R2", styles["td"]), Paragraph("Relational storage for sessions, judgments, and encrypted document storage.", styles["td"])],
    ]
    t_tech = Table(tech_table_data, colWidths=[115, 175, 225])
    t_tech.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), C_CYAN),
        ("GRID", (0, 0), (-1, -1), 0.5, C_BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(t_tech)

    story.append(PageBreak())  # Ends Page 6

    # ──────────────────────────────────────────────────────────── #
    # PAGE 7: CHAPTER 7 — SYSTEM DESIGN & USE CASE MODEL
    # ──────────────────────────────────────────────────────────── #
    story.append(make_header_banner("System Design & Use Case Model", "7", styles, C_PINK))
    story.append(Spacer(1, 8))

    story.append(Paragraph("<b>7.1 System Actors & Operational Roles</b>", styles["h2"]))
    story.append(Paragraph(
        "- <b>Advocate / Legal Practitioner</b>: Submits case narratives, reviews harvested precedents, analyzes the 5D heatmap, interacts with grounded RAG, and generates formal court briefs.<br/>"
        "- <b>Judicial Clerk / Student</b>: Explores legal issues, queries JurisConsult AI for doctrinal explanations, and analyzes statutory overlaps.<br/>"
        "- <b>Indian Kanoon API (External System)</b>: Supplies real-time court judgments, citations, and bench metadata upon receiving search queries.<br/>"
        "- <b>Groq AI LPU (External System)</b>: Executes ultra-low latency LLM inference for issue decomposition, authority scoring, and legal drafting.",
        styles["body"]
    ))

    story.append(Paragraph("<b>7.2 Use Case Diagram (System Boundary Model)</b>", styles["h2"]))
    story.append(draw_use_case_diagram())
    story.append(Spacer(1, 6))

    story.append(Paragraph("<b>7.3 Detailed Use Case Specifications</b>", styles["h2"]))
    
    uc_table_data = [
        [Paragraph("<b>Use Case ID & Title</b>", styles["th"]), Paragraph("<b>Actor(s)</b>", styles["th"]), Paragraph("<b>Operational Summary & System Action</b>", styles["th"])],
        [Paragraph("UC-01: Ingest Case Facts / PDF", styles["td"]), Paragraph("Advocate / Student", styles["td"]), Paragraph("User inputs case facts or uploads brief PDF. System validates input and initializes research session.", styles["td"])],
        [Paragraph("UC-02: Issue & Section Extraction", styles["td"]), Paragraph("Pipeline / Groq AI", styles["td"]), Paragraph("Llama 3.3 decomposes facts into structured acts, sections (e.g. 438 CrPC), and optimized queries.", styles["td"])],
        [Paragraph("UC-03: Retrieve & Rerank Precedents", styles["td"]), Paragraph("Celery / Kanoon / Groq", styles["td"]), Paragraph("Queries Kanoon API, fetches candidate judgments, and reranks via court authority (WLPI).", styles["td"])],
        [Paragraph("UC-04: View 5D Similarity Heatmap", styles["td"]), Paragraph("Advocate", styles["td"]), Paragraph("Displays interactive 5D matrix evaluating Factual, Statutory, Procedural, Relief, and Ratio dimensions.", styles["td"])],
        [Paragraph("UC-05: Grounded Precedent RAG", styles["td"]), Paragraph("Advocate", styles["td"]), Paragraph("Bounded conversational dialogue answering specific legal inquiries with clickable citation pills.", styles["td"])],
        [Paragraph("UC-06: Generate Court Submissions", styles["td"]), Paragraph("Advocate", styles["td"]), Paragraph("Compiles research into formal Indian court format (Synopsis, Dates, Arguments, Prayer).", styles["td"])],
    ]
    t_uc = Table(uc_table_data, colWidths=[140, 100, 275])
    t_uc.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), C_YELLOW),
        ("GRID", (0, 0), (-1, -1), 0.5, C_BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(t_uc)

    story.append(PageBreak())  # Ends Page 7

    # ──────────────────────────────────────────────────────────── #
    # PAGE 8: CHAPTER 8.1 — DETAILED DESIGN: CLASS DIAGRAM
    # ──────────────────────────────────────────────────────────── #
    story.append(make_header_banner("Detailed Design: High Level Design (HLD) - Class Diagram", "8.1", styles, C_CYAN))
    story.append(Spacer(1, 8))

    story.append(Paragraph("<b>8.1.1 Class Architecture & Object Model</b>", styles["h2"]))
    story.append(Paragraph(
        "VerdictIQ implements a clean domain-driven architecture. The aggregate root <b>ResearchSession</b> encapsulates the life cycle "
        "of a legal inquiry. It maintains a 1-to-1 relationship with <b>UploadedDocument</b> and a 1-to-many relationship with <b>Judgment</b> "
        "precedents. All cognitive operations (court memo generation, 5D matrix computation, grounded RAG, and JurisConsult AI) are "
        "encapsulated within <b>LegalIntelligenceService</b>, which interacts with Groq AI through the abstract <b>AIProvider</b> contract.",
        styles["body"]
    ))

    story.append(draw_class_diagram())
    story.append(Spacer(1, 6))

    story.append(Paragraph("<b>8.1.2 Class Responsibilities & Methods Inventory</b>", styles["h2"]))
    story.append(Paragraph("- <b>ResearchSession</b>: Manages session metadata, raw facts, serialized AI analysis JSON, and aggregate counts. Exposes `to_dict()` for clean API serialization.", styles["bullet"]))
    story.append(Paragraph("- <b>Judgment</b>: Stores retrieved Indian Kanoon records, court hierarchy, citation strings, extracted ratio decidendi paragraphs, and 5D similarity scores.", styles["bullet"]))
    story.append(Paragraph("- <b>UploadedDocument</b>: Stores transient metadata and extracted text from uploaded brief PDFs with encrypted Cloudflare R2 storage keys.", styles["bullet"]))
    story.append(Paragraph("- <b>LegalIntelligenceService</b>: Encapsulates `generate_court_memo()`, `compute_similarity_matrix()`, `chat_with_precedents()`, and `execute_jurisconsult()` with deterministic offline fallbacks.", styles["bullet"]))

    story.append(PageBreak())  # Ends Page 8

    # ──────────────────────────────────────────────────────────── #
    # PAGE 9: CHAPTER 8.1 — DETAILED DESIGN: SEQUENCE DIAGRAM
    # ──────────────────────────────────────────────────────────── #
    story.append(make_header_banner("Detailed Design: High Level Design (HLD) - Sequence Diagram", "8.1", styles, C_PEACH))
    story.append(Spacer(1, 8))

    story.append(Paragraph("<b>8.1.3 End-to-End Asynchronous Execution Flow</b>", styles["h2"]))
    story.append(Paragraph(
        "The sequence diagram below illustrates the end-to-end flow from the moment an advocate submits case facts on the React SPA "
        "to the final delivery of reranked precedents, 5D similarity metrics, and court-ready submissions via Server-Sent Events (SSE).",
        styles["body"]
    ))

    story.append(draw_sequence_diagram())
    story.append(Spacer(1, 6))

    story.append(Paragraph("<b>8.1.4 Asynchronous Pub/Sub & SSE Mechanics</b>", styles["h2"]))
    story.append(Paragraph(
        "1. <b>Session Initialization</b>: The client issues `POST /api/research`. FastAPI creates a database record with status `idle` and dispatches the task to the Celery queue via Redis.<br/>"
        "2. <b>Real-Time Event Streaming</b>: The React client immediately establishes an SSE connection to `/api/research/{id}/events`. As each pipeline stage completes (understanding, extracting, querying, searching, ranking, summarizing), the worker publishes progress events to the Redis channel `lawassist:events:{id}`, which FastAPI relays to the client.<br/>"
        "3. <b>Zero-Wait Offline Resilience</b>: If Redis is offline during local evaluation, the system executes the pipeline synchronously in under 20 seconds without throwing 500 errors.",
        styles["body"]
    ))

    story.append(PageBreak())  # Ends Page 9

    # ──────────────────────────────────────────────────────────── #
    # PAGE 10: CHAPTER 8.1 — DETAILED DESIGN: ER DIAGRAM
    # ──────────────────────────────────────────────────────────── #
    story.append(make_header_banner("Detailed Design: High Level Design (HLD) - ER Diagram", "8.1", styles, C_GREEN))
    story.append(Spacer(1, 8))

    story.append(Paragraph("<b>8.1.5 Relational Database Schema & Integrity Constraints</b>", styles["h2"]))
    story.append(Paragraph(
        "VerdictIQ's persistence layer is engineered with SQLAlchemy 2.0 in asynchronous mode. All entities inherit canonical 36-character "
        "UUID primary keys and timezone-aware timestamps. Foreign keys enforce `ON DELETE CASCADE` to guarantee that purging a research "
        "session automatically cleans up all associated judgments, uploaded documents, and bookmarks.",
        styles["body"]
    ))

    story.append(draw_er_diagram())
    story.append(Spacer(1, 6))

    story.append(Paragraph("<b>8.1.6 Key Entity Relationships & Query Optimization</b>", styles["h2"]))
    
    er_table_data = [
        [Paragraph("<b>Entity Table</b>", styles["th"]), Paragraph("<b>Primary Key</b>", styles["th"]), Paragraph("<b>Foreign Key(s) & Constraints</b>", styles["th"]), Paragraph("<b>Query Strategy & Indexing</b>", styles["th"])],
        [Paragraph("`users`", styles["td"]), Paragraph("`id` (UUID)", styles["td"]), Paragraph("Unique constraint on `email`", styles["td"]), Paragraph("Unique B-tree index on `email` for rapid authentication.", styles["td"])],
        [Paragraph("`research_sessions`", styles["td"]), Paragraph("`id` (UUID)", styles["td"]), Paragraph("`user_id` -> `users.id` (CASCADE)", styles["td"]), Paragraph("Indexes on `user_id`, `status`, and `created_at`.", styles["td"])],
        [Paragraph("`uploaded_documents`", styles["td"]), Paragraph("`id` (UUID)", styles["td"]), Paragraph("`session_id` -> `research_sessions.id` (UQ)", styles["td"]), Paragraph("Joined via `joinedload` for 1-to-1 single query retrieval.", styles["td"])],
        [Paragraph("`judgments`", styles["td"]), Paragraph("`id` (UUID)", styles["td"]), Paragraph("`session_id` -> `research_sessions.id`", styles["td"]), Paragraph("Secondary `selectinload` fetch; index on `similarity_score`.", styles["td"])],
        [Paragraph("`bookmarks`", styles["td"]), Paragraph("`id` (UUID)", styles["td"]), Paragraph("`user_id`, `session_id`, `judgment_id`", styles["td"]), Paragraph("Composite unique constraint `(user_id, judgment_id)`.", styles["td"])],
    ]
    t_er = Table(er_table_data, colWidths=[110, 80, 160, 165])
    t_er.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), C_YELLOW),
        ("GRID", (0, 0), (-1, -1), 0.5, C_BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(t_er)

    story.append(PageBreak())  # Ends Page 10

    # ──────────────────────────────────────────────────────────── #
    # PAGE 11: CHAPTER 8.2 — LOW LEVEL DESIGN: FLOWCHART
    # ──────────────────────────────────────────────────────────── #
    story.append(make_header_banner("Detailed Design: Low Level Design (LLD) - Process Flowchart", "8.2", styles, C_YELLOW))
    story.append(Spacer(1, 8))

    story.append(Paragraph("<b>8.2.1 Complete System Process Flowchart</b>", styles["h2"]))
    story.append(Paragraph(
        "The flowchart below outlines the granular internal logic of the VerdictIQ ingestion, search, reranking, and legal drafting engine.",
        styles["body"]
    ))

    story.append(draw_flowchart())
    story.append(Spacer(1, 6))

    story.append(Paragraph("<b>8.2.2 Granular Execution Stages Description</b>", styles["h2"]))
    story.append(Paragraph("1. <b>Fact Input & Text Sanitization</b>: User inputs case facts. System validates minimum character thresholds, filters control characters, and creates session record.", styles["bullet"]))
    story.append(Paragraph("2. <b>Stage 1-2 (Understanding & Extraction)</b>: Llama 3.3 identifies legal domain, relevant statutes (e.g. IPC vs BNS), and generates optimized search terms.", styles["bullet"]))
    story.append(Paragraph("3. <b>Stage 3-4 (Query Formulation & Harvesting)</b>: Constructs Boolean Kanoon queries, fetches candidate judgments with automatic token bucket rate limiting.", styles["bullet"]))
    story.append(Paragraph("4. <b>Stage 5-6 (Authority Scoring & Ratio Mining)</b>: Evaluates court hierarchy (Constitution Bench > High Court), extracts verbatim ratio paragraphs, and saves records.", styles["bullet"]))
    story.append(Paragraph("5. <b>On-Demand Cognitive Pipelines</b>: Generates 5D explainability matrix and court-ready submissions with synopsis, dates, arguments, and formal prayer.", styles["bullet"]))

    story.append(PageBreak())  # Ends Page 11

    # ──────────────────────────────────────────────────────────── #
    # PAGE 12: CHAPTER 8.2 — LOW LEVEL DESIGN: ALGORITHMS & PSEUDOCODE
    # ──────────────────────────────────────────────────────────── #
    story.append(make_header_banner("Detailed Design: Low Level Design (LLD) - Core Algorithms", "8.2", styles, C_PINK))
    story.append(Spacer(1, 8))

    story.append(Paragraph("<b>Algorithm 1: Authority-Aware Precedent Scoring (WLPI)</b>", styles["h2"]))
    story.append(Paragraph(
        "<b>Formula:</b> Composite Score = 0.50 * S_semantic + 0.35 * (W_court * 100) + 0.15 * (W_recency * 100)",
        styles["code"]
    ))
    story.append(Paragraph(
        "<b>Logic:</b> In Indian constitutional practice, a judgment delivered by a 5-judge Constitution Bench of the Supreme Court "
        "has binding pan-India authority under Article 141. Even if a High Court ruling has slightly higher word overlap, the apex court "
        "judgment must prevail. W_court assigns 1.00 for Constitution Benches (>= 5 judges), 0.90 for Full Benches, 0.85 for Division Benches, "
        "0.70 for High Courts, and 0.50 for subordinate tribunals.",
        styles["body"]
    ))

    story.append(Paragraph("<b>Algorithm 2: Explainable 5D Similarity Decomposition</b>", styles["h2"]))
    story.append(Paragraph(
        "<b>Formula:</b> S_composite = 0.25 * S_factual + 0.25 * S_statutory + 0.15 * S_procedural + 0.15 * S_relief + 0.20 * S_ratio",
        styles["code"]
    ))
    story.append(Paragraph(
        "<b>Logic:</b> Rather than returning a single black-box similarity score, VerdictIQ decomposes relevance into 5 transparent dimensions: "
        "(1) <i>Factual Alignment</i>: overlap in material occurrences; (2) <i>Statutory Alignment</i>: cross-statute matching (IPC/BNS, CrPC/BNSS); "
        "(3) <i>Procedural Posture</i>: litigation stage (FIR, Anticipatory Bail, Quashing 482, Trial, SLP); (4) <i>Relief Congruence</i>: equivalence "
        "of remedy sought; and (5) <i>Ratio Applicability</i>: direct binding force of the legal principle.",
        styles["body"]
    ))

    story.append(Paragraph("<b>Algorithm 3: Grounded Anti-Hallucination Retrieval Augmented Generation</b>", styles["h2"]))
    
    algo_box_data = [
        [Paragraph(
            "<b>Input:</b> User Query Q, Case Facts F, Retrieved Judgments J[1..N]<br/>"
            "<b>Output:</b> Hallucination-Free Answer A with Verifiable Citation Pills<br/>"
            "1. Construct Bound Context: Corpus = Facts F + Summaries & Verbatim Ratios of J[1..N].<br/>"
            "2. System Prompt: <i>'You are a senior Indian Legal Research Copilot. Answer strictly using the provided "
            "precedents. If an issue is not covered in the retrieved text, state explicitly that it is not covered. "
            "Do NOT fabricate case citations under any circumstances.'</i><br/>"
            "3. Execute completion with Groq Llama 3.3 70B at low temperature (T = 0.10).<br/>"
            "4. Post-process response: Match cited case titles and wrap into clickable UI citation pills: <code>[kanoonId:Title]</code>.<br/>"
            "5. Return validated grounded response.",
            styles["code"]
        )],
    ]
    t_algo = Table(algo_box_data, colWidths=[515])
    t_algo.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), C_WHITE),
        ("BOX", (0, 0), (-1, -1), 0.8, C_BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(t_algo)

    story.append(PageBreak())  # Ends Page 12

    # ──────────────────────────────────────────────────────────── #
    # PAGE 13: CHAPTER 9 (FACILITIES) & CHAPTER 10 (REFERENCES)
    # ──────────────────────────────────────────────────────────── #
    story.append(make_header_banner("Facilities Required & Bibliography", "9 & 10", styles, C_CYAN))
    story.append(Spacer(1, 8))

    story.append(Paragraph("<b>9. Facilities Required for System Execution</b>", styles["h2"]))
    story.append(Paragraph(
        "- <b>Hardware</b>: Workstation with Intel Core i5/Ryzen 5+, 16GB RAM, 20GB SSD space. Cloud compute: 1 CPU, 1GB RAM on Render PaaS.<br/>"
        "- <b>Software & Runtimes</b>: Python 3.12+, Node.js 20+, FastAPI, Pydantic v2, React 19, Vite 6, Tailwind CSS v4, Celery, Redis, ReportLab.<br/>"
        "- <b>External Cloud APIs</b>: Groq Cloud LPU (Llama 3.3 70B Versatile), Indian Kanoon REST API, Cloudflare R2 Storage (S3 API).<br/>"
        "- <b>Development Tools</b>: Visual Studio Code, Git, GitHub, Pytest (40 automated tests), Vite Test Runner, Postman.",
        styles["body"]
    ))

    story.append(Spacer(1, 4))
    story.append(Paragraph("<b>10. Bibliography & References (IEEE Format)</b>", styles["h2"]))
    
    refs = [
        "[1] I. Chalkidis, M. Fergadiotis, P. Malakasiotis, N. Aletras, and I. Androutsopoulos, \"LEGAL-BERT: The Muppets straight out of Law School,\" in <i>Findings of the Association for Computational Linguistics (ACL)</i>, 2020, pp. 2898-2904.",
        "[2] P. Lewis et al., \"Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks,\" in <i>Advances in Neural Information Processing Systems (NeurIPS)</i>, vol. 33, 2020, pp. 9459-9474.",
        "[3] P. Bhattacharya, K. Hiware, S. Rajgaria, N. Pochhi, K. Ghosh, and S. Ghosh, \"A Comparative Study of Precedent Retrieval Approaches in the Indian Legal Domain,\" in <i>Proc. 42nd ACM SIGIR</i>, 2019, pp. 1205-1208.",
        "[4] L. K. Branting, B. Pfeifer, B. Brown, L. Merkhofer, and C. Lungwitz, \"Scalable and Explainable Legal Attribute Evaluation,\" in <i>Artificial Intelligence and Law</i>, vol. 29, no. 2, pp. 213-238, 2021.",
        "[5] A. Joshi, R. Shrivastava, and K. Ghosh, \"Automated Rhetorical Role Labeling in Indian Legal Judgments,\" in <i>IEEE Transactions on Computational Social Systems</i>, vol. 10, no. 4, pp. 1822-1831, Aug. 2023.",
        "[6] A. Vaswani et al., \"Attention Is All You Need,\" in <i>Advances in Neural Information Processing Systems (NeurIPS)</i>, vol. 30, 2017.",
        "[7] D. D. Basu, <i>Introduction to the Constitution of India</i>, 26th ed. Nagpur, India: LexisNexis Butterworths Wadhwa, 2022.",
        "[8] R. V. Kelkar, <i>Criminal Procedure</i>, 7th ed. Lucknow, India: Eastern Book Company, 2021.",
        "[9] Indian Kanoon Official Portal, \"Indian Kanoon REST API Documentation,\" [Online]. Available: https://indiankanoon.org/api/",
        "[10] <i>Arnesh Kumar v. State of Bihar</i>, (2014) 8 SCC 273 (Supreme Court guidelines on arrest and anticipatory bail under Section 438 CrPC).",
    ]

    for ref in refs:
        story.append(Paragraph(ref, styles["bullet"]))

    story.append(PageBreak())  # Ends Page 13

    # ──────────────────────────────────────────────────────────── #
    # PAGE 14: 10-SLIDE PRESENTATION DIGEST & PROJECT SIGN-OFF
    # ──────────────────────────────────────────────────────────── #
    story.append(make_header_banner("10-Slide Presentation Digest & Defense Highlights", "Summary", styles, C_GREEN))
    story.append(Spacer(1, 8))

    story.append(Paragraph("<b>Summary of 10-Slide Major Project Presentation Deck</b>", styles["h2"]))
    
    ppt_digest_data = [
        [Paragraph("<b>Slide #</b>", styles["th"]), Paragraph("<b>Slide Title</b>", styles["th"]), Paragraph("<b>Core Presentation Talking Points & Viva Defense Highlights</b>", styles["th"])],
        [Paragraph("Slide 1", styles["td"]), Paragraph("Title & Team Overview", styles["td"]), Paragraph("Project Title, Team Lead (Partha Shankar), Guide, College, and academic objectives.", styles["td"])],
        [Paragraph("Slide 2", styles["td"]), Paragraph("Problem & Motivation", styles["td"]), Paragraph("5 Crore pending cases, failure of Boolean searches, and risk of generic LLM hallucinations.", styles["td"])],
        [Paragraph("Slide 3", styles["td"]), Paragraph("Objectives & Scope", styles["td"]), Paragraph("6 core objectives: Fact parsing, Kanoon harvesting, WLPI reranking, 5D heatmap, court memos.", styles["td"])],
        [Paragraph("Slide 4", styles["td"]), Paragraph("Literature Survey", styles["td"]), Paragraph("Analysis of LEGAL-BERT, RAG, and citation networks; limitations of Kanoon and SCC.", styles["td"])],
        [Paragraph("Slide 5", styles["td"]), Paragraph("System Architecture", styles["td"]), Paragraph("React 19 SPA on Cloudflare Pages, FastAPI on Render, Celery worker, Groq LPU.", styles["td"])],
        [Paragraph("Slide 6", styles["td"]), Paragraph("6-Stage AI Pipeline", styles["td"]), Paragraph("Step-by-step progress from facts (10%) to ratio mining (100%) and 5D explainability matrix.", styles["td"])],
        [Paragraph("Slide 7", styles["td"]), Paragraph("Subsystems & Memos", styles["td"]), Paragraph("Grounded precedent RAG chat, JurisConsult AI copilot, and High Court written submissions.", styles["td"])],
        [Paragraph("Slide 8", styles["td"]), Paragraph("Database & Data Flow", styles["td"]), Paragraph("6 relational tables, SQLAlchemy 2.0 async mode, and offline broker resilience.", styles["td"])],
        [Paragraph("Slide 9", styles["td"]), Paragraph("Verification & Testing", styles["td"]), Paragraph("40/40 Pytest tests passing (100%), 8.8s Vite build, and sub-25s end-to-end execution.", styles["td"])],
        [Paragraph("Slide 10", styles["td"]), Paragraph("Conclusion & Future Scope", styles["td"]), Paragraph("Democratization of legal research; future roadmap for Indian vernacular languages.", styles["td"])],
    ]
    t_ppt = Table(ppt_digest_data, colWidths=[45, 130, 340])
    t_ppt.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), C_YELLOW),
        ("GRID", (0, 0), (-1, -1), 0.5, C_BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
    ]))
    story.append(t_ppt)

    story.append(Spacer(1, 12))

    # Official Sign-Off Box
    signoff_data = [
        [
            Paragraph("<b>STUDENT SIGNATURE:</b><br/><br/>___________________________<br/><b>Partha Shankar</b><br/>Team Lead & AI Systems Engineer", styles["body"]),
            Paragraph("<b>INTERNAL GUIDE SIGNATURE:</b><br/><br/>___________________________<br/><b>Dr. [Internal Guide Name]</b><br/>Professor, Dept. of CSE", styles["body"]),
            Paragraph("<b>HEAD OF DEPARTMENT:</b><br/><br/>___________________________<br/><b>Dr. [HOD Name]</b><br/>Professor & Head, Dept. of CSE", styles["body"]),
        ],
    ]
    t_signoff = Table(signoff_data, colWidths=[170, 175, 170])
    t_signoff.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), C_WHITE),
        ("BOX", (0, 0), (-1, -1), 0.8, C_BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(t_signoff)

    # Build PDF with custom NumberedCanvas
    doc.build(story, canvasmaker=NumberedCanvas)
    print(f"Successfully generated PDF at: {target_pdf_path}")


if __name__ == "__main__":
    out_path = os.path.join("major project docs", "VerdictIQ_Major_Project_Report.pdf")
    build_pdf_report(out_path)
