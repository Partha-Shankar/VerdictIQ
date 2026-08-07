"""
Unit tests for IndianKanoonService, HTML judgment parser, and exception mappings.
"""

from __future__ import annotations

from app.services.search.kanoon_service import IndianKanoonService, KanoonDocument


def test_kanoon_service_initialization() -> None:
    service = IndianKanoonService(api_key="test_kanoon_key_123")
    assert service.api_key == "test_kanoon_key_123"
    assert service.base_url == "https://api.indiankanoon.org"


def test_parse_judgment_html() -> None:
    service = IndianKanoonService()
    sample_html = """
    <html>
    <head><title>State of Maharashtra vs Ramesh</title></head>
    <body>
        <h1>State of Maharashtra vs Ramesh</h1>
        <p>Bench: Hon'ble Mr. Justice D.Y. Chandrachud, Hon'ble Mr. Justice A.S. Bopanna</p>
        <p id="p_1">This is the first paragraph regarding Section 438 CrPC.</p>
        <p id="p_2">This is the second paragraph discussing anticipatory bail principles.</p>
    </body>
    </html>
    """

    doc: KanoonDocument = service.parse_judgment_html(
        doc_id="123456",
        title="State of Maharashtra vs Ramesh",
        raw_html=sample_html,
    )

    assert doc.kanoon_id == "123456"
    assert doc.title == "State of Maharashtra vs Ramesh"
    assert len(doc.paragraphs) == 3
    assert "Bench" in doc.paragraphs[0].text
    assert doc.paragraphs[1].paragraph_number == 2
    assert "Section 438 CrPC" in doc.paragraphs[1].text
    assert doc.paragraphs[2].paragraph_number == 3
    assert "anticipatory bail" in doc.paragraphs[2].text
    assert doc.indian_kanoon_url == "https://indiankanoon.org/doc/123456/"


def test_clean_html_snippet() -> None:
    service = IndianKanoonService()
    cleaned = service._clean_html_snippet("<b>Anticpatory</b> <i>Bail</i>")
    assert cleaned == "Anticpatory Bail"
