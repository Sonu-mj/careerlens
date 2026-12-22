"""Unit tests for PDF/DOCX parsing, section detection, and privacy masking."""

from io import BytesIO

import docx
import fitz
import pytest

from app.core.exceptions import AppException
from app.parsers.docx_parser import parse_docx_bytes
from app.parsers.pdf_parser import parse_pdf_bytes
from app.parsers.section_detector import detect_sections, mask_sensitive_preview


def _build_sample_pdf_bytes(*, encrypted_password: str | None = None) -> bytes:
    doc = fitz.open()
    page1 = doc.new_page()
    page1.insert_text(
        (72, 72),
        (
            "Aarav Sharma\n"
            "aarav.sharma@example.edu | +91 98765 43210 | github.com/aarav\n\n"
            "PROFESSIONAL SUMMARY\n"
            "Final-year computer science student building Python and React apps.\n\n"
            "TECHNICAL SKILLS\n"
            "Python, FastAPI, PostgreSQL, React, TypeScript\n\n"
            "SOFT SKILLS\n"
            "Technical writing, team collaboration\n\n"
            "EDUCATION\n"
            "B.Tech in Computer Science, ABC Institute (2022 - 2026)"
        ),
    )
    page2 = doc.new_page()
    page2.insert_text(
        (72, 72),
        (
            "INTERNSHIPS\n"
            "- Backend Engineering Intern at Acme Labs (3 months)\n\n"
            "EXPERIENCE\n"
            "- Open Source Contributor, FastAPI Ecosystem\n\n"
            "PROJECTS\n"
            "- CareerLens AI: Built deterministic resume scoring engine\n\n"
            "CERTIFICATIONS\n"
            "- AWS Certified Cloud Practitioner\n\n"
            "ACHIEVEMENTS\n"
            "- Winner, Smart Campus Hackathon 2025"
        ),
    )
    if encrypted_password:
        return doc.tobytes(
            encryption=fitz.PDF_ENCRYPT_AES_256,
            user_pw=encrypted_password,
            owner_pw="owner-secret",
        )
    return doc.tobytes()


def _build_sample_docx_bytes(*, include_text: bool = True) -> bytes:
    document = docx.Document()
    if include_text:
        header = document.sections[0].header
        header.paragraphs[0].text = "Priya Nair | priya.nair@example.edu | +1-555-234-5678"
        document.add_heading("Professional Summary", level=1)
        document.add_paragraph("Backend developer focused on APIs and SQL optimization.")
        document.add_heading("Technical Skills", level=1)
        document.add_paragraph("Python, Django, FastAPI", style="List Bullet")
        document.add_heading("Projects", level=1)
        table = document.add_table(rows=2, cols=2)
        table.cell(0, 0).text = "Project"
        table.cell(0, 1).text = "Stack"
        table.cell(1, 0).text = "Log Analyzer"
        table.cell(1, 1).text = "Python, PostgreSQL"
    buf = BytesIO()
    document.save(buf)
    return buf.getvalue()


def test_pdf_parser_extracts_multipage_text_and_all_sections() -> None:
    pdf_bytes = _build_sample_pdf_bytes()
    extracted = parse_pdf_bytes(pdf_bytes)

    assert extracted.layout_signals.page_count == 2
    assert extracted.layout_signals.bullet_count >= 5
    assert len(extracted.pages) == 2
    assert extracted.pages[0].page_number == 1
    assert extracted.pages[1].page_number == 2

    sections = detect_sections(extracted.pages)
    section_types = {sec.section_type for sec in sections}
    assert {
        "contact_information",
        "professional_summary",
        "technical_skills",
        "soft_skills",
        "education",
        "internships",
        "experience",
        "projects",
        "certifications",
        "achievements",
    }.issubset(section_types)

    masked = mask_sensitive_preview(extracted.full_text)
    assert "aarav.sharma@example.edu" not in masked
    assert "[EMAIL MASKED]" in masked


def test_pdf_parser_rejects_password_protected_and_blank_pdfs() -> None:
    locked = _build_sample_pdf_bytes(encrypted_password="secret-password")
    with pytest.raises(AppException) as locked_exc:
        parse_pdf_bytes(locked)
    assert locked_exc.value.code == "PASSWORD_PROTECTED_DOCUMENT"

    blank_doc = fitz.open()
    blank_doc.new_page()
    blank_bytes = blank_doc.tobytes()
    with pytest.raises(AppException) as blank_exc:
        parse_pdf_bytes(blank_bytes)
    assert blank_exc.value.code == "MISSING_TEXT"


def test_docx_parser_extracts_header_tables_bullets_and_sections() -> None:
    docx_bytes = _build_sample_docx_bytes(include_text=True)
    extracted = parse_docx_bytes(docx_bytes)

    assert extracted.layout_signals.has_tables is True
    assert extracted.layout_signals.bullet_count >= 1
    assert "priya.nair@example.edu" in extracted.full_text
    assert "Log Analyzer | Python, PostgreSQL" in extracted.full_text

    sections = detect_sections(extracted.pages)
    types = {sec.section_type for sec in sections}
    assert {"contact_information", "professional_summary", "technical_skills", "projects"}.issubset(
        types
    )


def test_docx_parser_rejects_empty_text_document() -> None:
    empty_docx = _build_sample_docx_bytes(include_text=False)
    with pytest.raises(AppException) as exc_info:
        parse_docx_bytes(empty_docx)
    assert exc_info.value.code == "MISSING_TEXT"
