"""In-memory DOCX extraction using python-docx."""

from io import BytesIO
import math

import docx
from docx.oxml.ns import qn
from fastapi import status

from app.core.exceptions import AppException
from app.parsers.pdf_parser import ExtractedDocumentData
from app.parsers.section_detector import count_bullets
from app.schemas.parser import LayoutSignalsOut, PageMetadataOut


def _is_bullet_paragraph(paragraph: docx.text.paragraph.Paragraph) -> bool:
    style_name = (paragraph.style.name or "").lower() if paragraph.style else ""
    if "list" in style_name or "bullet" in style_name:
        return True
    p_pr = paragraph._p.pPr
    if p_pr is not None and p_pr.find(qn("w:numPr")) is not None:
        return True
    return False


def _paragraph_has_page_break(paragraph: docx.text.paragraph.Paragraph) -> bool:
    for br in paragraph._p.findall(f".//{qn('w:br')}"):
        if br.get(qn("w:type")) == "page":
            return True
    return False


def parse_docx_bytes(raw_bytes: bytes) -> ExtractedDocumentData:
    """Extract text, paragraphs, tables, and layout signals from in-memory DOCX bytes."""
    try:
        document = docx.Document(BytesIO(raw_bytes))
    except Exception as exc:
        raise AppException(
            code="CORRUPT_DOCUMENT",
            message="The uploaded DOCX file is corrupted or cannot be parsed.",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        ) from exc

    lines_by_page: list[list[str]] = [[]]
    bullet_count = 0

    # Extract header lines (often hold contact information)
    seen_headers: set[str] = set()
    for section in document.sections:
        for para in section.header.paragraphs:
            text = para.text.strip()
            if text and text not in seen_headers:
                seen_headers.add(text)
                lines_by_page[0].append(text)

    # Extract body paragraphs and track explicit page breaks
    for para in document.paragraphs:
        text = para.text.strip()
        if text:
            if _is_bullet_paragraph(para) and not text.startswith(("•", "-", "*")):
                lines_by_page[-1].append(f"• {text}")
                bullet_count += 1
            else:
                lines_by_page[-1].append(text)
        if _paragraph_has_page_break(para):
            lines_by_page.append([])

    # Extract table rows cleanly
    has_tables = len(document.tables) > 0
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip().replace("\n", " ") for cell in row.cells]
            non_empty = [c for c in cells if c]
            if non_empty:
                lines_by_page[-1].append(" | ".join(non_empty))

    # Filter empty trailing page if break occurred at document end
    non_empty_pages = [page_lines for page_lines in lines_by_page if page_lines]
    full_text = "\n".join("\n".join(page_lines) for page_lines in non_empty_pages).strip()

    if not full_text:
        raise AppException(
            code="MISSING_TEXT",
            message="The uploaded DOCX document contains no extractable text.",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )

    total_words = len(full_text.split())
    # If no explicit page breaks exist, estimate pages (~450 words/page) while keeping page segments
    pages: list[PageMetadataOut] = []
    if len(non_empty_pages) > 1:
        for idx, page_lines in enumerate(non_empty_pages, start=1):
            p_text = "\n".join(page_lines).strip()
            pages.append(
                PageMetadataOut(
                    page_number=idx,
                    char_count=len(p_text),
                    word_count=len(p_text.split()),
                    line_count=len(page_lines),
                    text=p_text,
                )
            )
    else:
        pages.append(
            PageMetadataOut(
                page_number=1,
                char_count=len(full_text),
                word_count=total_words,
                line_count=len(non_empty_pages[0]),
                text=full_text,
            )
        )

    estimated_page_count = max(len(pages), math.ceil(total_words / 450))
    total_bullets = max(bullet_count, count_bullets(full_text))

    signals = LayoutSignalsOut(
        page_count=estimated_page_count,
        word_count=total_words,
        char_count=len(full_text),
        bullet_count=total_bullets,
        has_tables=has_tables,
        multi_column_suspected=False,
        image_only_suspected=False,
    )
    return ExtractedDocumentData(full_text=full_text, pages=pages, layout_signals=signals)
