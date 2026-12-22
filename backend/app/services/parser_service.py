"""Resume parsing service orchestrating in-memory validation, extraction, and section detection."""

import logging

from fastapi import UploadFile

from app.core.config import Settings
from app.parsers.docx_parser import parse_docx_bytes
from app.parsers.pdf_parser import ExtractedDocumentData, parse_pdf_bytes
from app.parsers.section_detector import detect_sections, mask_sensitive_preview
from app.parsers.validator import read_and_validate_upload
from app.schemas.parser import ParsedResumeOut

logger = logging.getLogger("careerlens.parser")


async def parse_uploaded_resume(
    upload_file: UploadFile,
    *,
    settings: Settings,
) -> ParsedResumeOut:
    """Validate and parse PDF/DOCX bytes in memory without saving files or logging resume content."""
    validated = await read_and_validate_upload(
        upload_file,
        max_upload_bytes=settings.max_upload_bytes,
    )

    extracted: ExtractedDocumentData
    if validated.file_type == "pdf":
        extracted = parse_pdf_bytes(validated.raw_bytes, max_pages=settings.max_pdf_pages)
    else:
        extracted = parse_docx_bytes(validated.raw_bytes)

    sections = detect_sections(extracted.pages)
    masked_preview = mask_sensitive_preview(extracted.full_text)

    # Privacy-safe operational log: zero resume text or personal data logged.
    logger.info(
        "parsed_resume file_type=%s size_bytes=%s page_count=%s word_count=%s sections=%s",
        validated.file_type,
        len(validated.raw_bytes),
        extracted.layout_signals.page_count,
        extracted.layout_signals.word_count,
        len(sections),
    )

    return ParsedResumeOut(
        source_filename=validated.filename,
        file_type=validated.file_type,
        file_size_bytes=len(validated.raw_bytes),
        extracted_text=extracted.full_text,
        masked_preview_text=masked_preview,
        pages=extracted.pages,
        sections=sections,
        layout_signals=extracted.layout_signals,
        privacy_notice="Processed strictly in memory. Original file was discarded and never saved to disk.",
    )
