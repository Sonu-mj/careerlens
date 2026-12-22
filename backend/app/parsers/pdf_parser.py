"""In-memory PDF extraction using PyMuPDF (fitz)."""

from dataclasses import dataclass

import fitz
from fastapi import status

from app.core.exceptions import AppException
from app.parsers.section_detector import count_bullets
from app.schemas.parser import LayoutSignalsOut, PageMetadataOut


@dataclass
class ExtractedDocumentData:
    """Raw extracted document text, page metadata, and layout signals."""

    full_text: str
    pages: list[PageMetadataOut]
    layout_signals: LayoutSignalsOut


def _detect_multi_column_blocks(page: fitz.Page) -> bool:
    """Heuristic check for side-by-side multi-column text blocks on a PDF page."""
    try:
        blocks = page.get_text("blocks")
    except Exception:
        return False

    page_width = float(page.rect.width or 1.0)
    text_blocks = [
        b for b in blocks if len(b) >= 5 and isinstance(b[4], str) and b[4].strip()
    ]
    if len(text_blocks) < 4:
        return False

    left_blocks = [b for b in text_blocks if float(b[0]) < page_width * 0.35]
    right_blocks = [b for b in text_blocks if float(b[0]) > page_width * 0.48]
    return len(left_blocks) >= 2 and len(right_blocks) >= 2


def parse_pdf_bytes(raw_bytes: bytes, *, max_pages: int = 20) -> ExtractedDocumentData:
    """Extract text and layout signals from in-memory PDF bytes via PyMuPDF."""
    try:
        doc = fitz.open(stream=raw_bytes, filetype="pdf")
    except Exception as exc:
        raise AppException(
            code="CORRUPT_DOCUMENT",
            message="The uploaded PDF appears corrupted or unreadable.",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        ) from exc

    try:
        if doc.needs_pass:
            raise AppException(
                code="PASSWORD_PROTECTED_DOCUMENT",
                message="Password-protected PDF documents cannot be processed.",
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        if doc.is_encrypted and not doc.authenticate(""):
            raise AppException(
                code="PASSWORD_PROTECTED_DOCUMENT",
                message="Encrypted PDF documents cannot be processed.",
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        page_count = doc.page_count
        if page_count == 0:
            raise AppException(
                code="CORRUPT_DOCUMENT",
                message="The uploaded PDF contains zero pages.",
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        if page_count > max_pages:
            raise AppException(
                code="TOO_MANY_PAGES",
                message=f"PDF exceeds the maximum supported limit of {max_pages} pages.",
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        pages: list[PageMetadataOut] = []
        has_tables = False
        multi_column_suspected = False
        total_images = 0

        for idx in range(page_count):
            page = doc.load_page(idx)
            page_text = (page.get_text("text") or "").strip()
            total_images += len(page.get_images(full=False))

            if _detect_multi_column_blocks(page):
                multi_column_suspected = True

            try:
                tables = page.find_tables()
                if tables and len(tables.tables) > 0:
                    has_tables = True
            except Exception:
                pass

            lines = [ln for ln in page_text.splitlines() if ln.strip()]
            words = page_text.split()
            pages.append(
                PageMetadataOut(
                    page_number=idx + 1,
                    char_count=len(page_text),
                    word_count=len(words),
                    line_count=len(lines),
                    text=page_text,
                )
            )

        full_text = "\n\n".join(p.text for p in pages if p.text).strip()
        if not full_text:
            if total_images > 0:
                raise AppException(
                    code="EMPTY_OR_SCANNED_DOCUMENT",
                    message=(
                        "No extractable text was found in this PDF. "
                        "Scanned or image-only PDFs are not supported."
                    ),
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                )
            raise AppException(
                code="MISSING_TEXT",
                message="The uploaded PDF contains no extractable text.",
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        word_count = sum(p.word_count for p in pages)
        char_count = len(full_text)
        signals = LayoutSignalsOut(
            page_count=page_count,
            word_count=word_count,
            char_count=char_count,
            bullet_count=count_bullets(full_text),
            has_tables=has_tables,
            multi_column_suspected=multi_column_suspected,
            image_only_suspected=False,
        )
        return ExtractedDocumentData(full_text=full_text, pages=pages, layout_signals=signals)
    finally:
        doc.close()
