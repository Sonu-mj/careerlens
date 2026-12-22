"""Deterministic resume section candidate detection and preview masking."""

from dataclasses import dataclass, field
import re
from typing import Literal

from app.schemas.parser import DetectedSectionOut, PageMetadataOut

SectionType = Literal[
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

_SECTION_PATTERNS: list[tuple[SectionType, re.Pattern[str]]] = [
    (
        "contact_information",
        re.compile(r"^(contact(\s+information|\s+details)?|personal\s+details)$", re.I),
    ),
    (
        "professional_summary",
        re.compile(
            r"^(professional\s+summary|executive\s+summary|career\s+summary|summary|profile|objective|career\s+objective|about\s+me)$",
            re.I,
        ),
    ),
    (
        "technical_skills",
        re.compile(
            r"^(technical\s+skills|core\s+competencies|skills|tech\s+stack|technologies|tools\s*(&|and)\s*technologies|programming\s+languages)$",
            re.I,
        ),
    ),
    (
        "soft_skills",
        re.compile(r"^(soft\s+skills|interpersonal\s+skills|core\s+strengths|strengths)$", re.I),
    ),
    (
        "education",
        re.compile(r"^(education|academic\s+background|academic\s+qualifications|academics)$", re.I),
    ),
    (
        "internships",
        re.compile(
            r"^(internships?|internship\s+experience|industrial\s+training|trainings?)$", re.I
        ),
    ),
    (
        "experience",
        re.compile(
            r"^(work\s+experience|professional\s+experience|employment(\s+history)?|experience|career\s+history)$",
            re.I,
        ),
    ),
    (
        "projects",
        re.compile(
            r"^(projects|key\s+projects|academic\s+projects|personal\s+projects|selected\s+projects)$",
            re.I,
        ),
    ),
    (
        "certifications",
        re.compile(
            r"^(certifications?|licenses?\s*(&|and)\s*certifications?|certificates?|courses?)$",
            re.I,
        ),
    ),
    (
        "achievements",
        re.compile(
            r"^(achievements?|awards?(\s*(&|and)\s*honors?)?|honors?|accomplishments?|hackathons?|extracurricular(\s+activities)?)$",
            re.I,
        ),
    ),
]

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3,5}\)?[\s.-]?)\d{3,5}[\s.-]?\d{3,5}")
_CONTACT_SIGNAL_RE = re.compile(
    r"(@|linkedin\.com|github\.com|\+?\d[\d\s\-()]{7,}\d)", re.IGNORECASE
)
_BULLET_LINE_RE = re.compile(r"^\s*(?:[•●◦▪\-*]|\d+[.)])\s+")


@dataclass
class _SectionAccumulator:
    section_type: SectionType
    heading: str
    page_numbers: list[int] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)

    def add_line(self, line: str, page_number: int) -> None:
        self.lines.append(line)
        if page_number not in self.page_numbers:
            self.page_numbers.append(page_number)


def _normalize_heading_candidate(line: str) -> str:
    cleaned = re.sub(r"^[\s•●◦▪\-*#]+", "", line).strip()
    cleaned = cleaned.rstrip(":|-_ ").strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned


def classify_heading(line: str) -> SectionType | None:
    """Return a canonical SectionType if the line looks like a resume section heading."""
    candidate = _normalize_heading_candidate(line)
    if not candidate or len(candidate) > 55 or len(candidate.split()) > 6:
        return None
    for section_type, pattern in _SECTION_PATTERNS:
        if pattern.match(candidate):
            return section_type
    return None


def count_bullets(text: str) -> int:
    """Count bullet-style lines across extracted document text."""
    return sum(1 for line in text.splitlines() if _BULLET_LINE_RE.match(line))


def mask_sensitive_preview(text: str) -> str:
    """Mask email addresses and phone numbers for privacy-safe UI preview."""
    masked = _EMAIL_RE.sub("[EMAIL MASKED]", text)
    masked = _PHONE_RE.sub("[PHONE MASKED]", masked)
    return masked


def detect_sections(pages: list[PageMetadataOut]) -> list[DetectedSectionOut]:
    """Segment extracted page lines into candidate resume sections retaining page numbers."""
    accumulators: list[_SectionAccumulator] = []
    current: _SectionAccumulator | None = None
    preamble_lines: list[tuple[int, str]] = []

    for page in pages:
        for raw_line in page.text.splitlines():
            line = raw_line.strip()
            if not line:
                continue

            matched_type = classify_heading(line)
            if matched_type is not None:
                if preamble_lines and not accumulators:
                    contact_acc = _SectionAccumulator(
                        section_type="contact_information",
                        heading="Header / Contact Candidate",
                    )
                    other_acc = _SectionAccumulator(section_type="other", heading="Document Header")
                    for p_num, p_line in preamble_lines:
                        if _CONTACT_SIGNAL_RE.search(p_line) or len(contact_acc.lines) == 0:
                            contact_acc.add_line(p_line, p_num)
                        else:
                            other_acc.add_line(p_line, p_num)
                    if contact_acc.lines:
                        accumulators.append(contact_acc)
                    if other_acc.lines:
                        accumulators.append(other_acc)
                    preamble_lines.clear()

                current = _SectionAccumulator(
                    section_type=matched_type,
                    heading=_normalize_heading_candidate(line),
                    page_numbers=[page.page_number],
                )
                accumulators.append(current)
            elif current is None:
                preamble_lines.append((page.page_number, line))
            else:
                current.add_line(line, page.page_number)

    if preamble_lines and not accumulators:
        fallback_acc = _SectionAccumulator(
            section_type="contact_information"
            if any(_CONTACT_SIGNAL_RE.search(ln) for _, ln in preamble_lines)
            else "other",
            heading="Extracted Content",
        )
        for p_num, p_line in preamble_lines:
            fallback_acc.add_line(p_line, p_num)
        accumulators.append(fallback_acc)

    results: list[DetectedSectionOut] = []
    for acc in accumulators:
        if not acc.lines:
            continue
        content = "\n".join(acc.lines)
        preview = content[:240] + ("..." if len(content) > 240 else "")
        results.append(
            DetectedSectionOut(
                section_type=acc.section_type,
                heading=acc.heading,
                page_numbers=acc.page_numbers,
                line_count=len(acc.lines),
                content=content,
                content_preview=preview,
            )
        )
    return results
