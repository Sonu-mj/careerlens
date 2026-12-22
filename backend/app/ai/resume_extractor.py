"""Structured resume extraction orchestrator with single retry on invalid structured output."""

import logging

from fastapi import status
from pydantic import ValidationError

from app.ai.client import GeminiClientWrapper
from app.ai.prompts import (
    RESUME_EXTRACTION_SYSTEM_PROMPT,
    build_resume_extraction_prompt,
    build_retry_correction_prompt,
)
from app.ai.skill_normalizer import normalize_extracted_profile
from app.core.config import Settings
from app.core.exceptions import AppException
from app.schemas.extraction import ExtractedResumeProfileDTO
from app.schemas.parser import ParsedResumeOut

logger = logging.getLogger("careerlens.ai.extractor")


def extract_resume_profile(
    parsed: ParsedResumeOut,
    *,
    settings: Settings,
    ai_client: GeminiClientWrapper | None = None,
) -> ExtractedResumeProfileDTO:
    """Extract and validate structured resume intelligence, retrying once on schema failure."""
    client = ai_client or GeminiClientWrapper(settings)
    base_prompt = build_resume_extraction_prompt(parsed)
    prompt = base_prompt

    last_error: str = ""
    for attempt in range(2):
        try:
            raw_json = client.generate_structured_json(
                system_prompt=RESUME_EXTRACTION_SYSTEM_PROMPT,
                user_prompt=prompt,
                response_schema=ExtractedResumeProfileDTO,
            )
            validated = ExtractedResumeProfileDTO.model_validate_json(raw_json)
            return normalize_extracted_profile(validated)
        except ValidationError as exc:
            last_error = str(exc)
            logger.warning("ai_structured_output_validation_failed attempt=%s", attempt + 1)
            prompt = build_retry_correction_prompt(base_prompt, last_error[:500])
        except AppException as exc:
            if exc.code == "AI_INVALID_STRUCTURED_OUTPUT" and attempt == 0:
                last_error = exc.message
                logger.warning("ai_empty_output_retrying attempt=1")
                prompt = build_retry_correction_prompt(base_prompt, last_error)
                continue
            raise

    raise AppException(
        code="AI_INVALID_STRUCTURED_OUTPUT",
        message="AI returned invalid structured data after retry. Please try again.",
        status_code=status.HTTP_502_BAD_GATEWAY,
    )
