"""Pydantic v2 schemas for document ingestion and deterministic parsing."""

from typing import Literal

from pydantic import BaseModel, Field


class PageMetadataOut(BaseModel):
    """Extracted text and metrics for a single page."""

    page_number: int = Field(ge=1)
    char_count: int = Field(ge=0)
    word_count: int = Field(ge=0)
    line_count: int = Field(ge=0)
    text: str


class DetectedSectionOut(BaseModel):
    """Candidate resume section identified deterministically from headings/patterns."""

    section_type: Literal[
        "contact_information",
        "professional_summary",
        "technical_skills",
        "soft_skills",
        "education",
        "experience",
        "internships",
        "projects",
        "certifications",
        "achievements",
        "other",
    ]
    heading: str
    page_numbers: list[int] = Field(default_factory=list)
    line_count: int = Field(ge=0)
    content: str
    content_preview: str


class LayoutSignalsOut(BaseModel):
    """Deterministic structural and readability signals extracted from the document."""

    page_count: int = Field(ge=1)
    word_count: int = Field(ge=0)
    char_count: int = Field(ge=0)
    bullet_count: int = Field(ge=0)
    has_tables: bool = False
    multi_column_suspected: bool = False
    image_only_suspected: bool = False


class ParsedResumeOut(BaseModel):
    """Structured output returned by the Phase 03 in-memory document parser."""

    source_filename: str
    file_type: Literal["pdf", "docx"]
    file_size_bytes: int = Field(ge=1)
    extracted_text: str
    masked_preview_text: str
    pages: list[PageMetadataOut] = Field(default_factory=list)
    sections: list[DetectedSectionOut] = Field(default_factory=list)
    layout_signals: LayoutSignalsOut
    privacy_notice: str
