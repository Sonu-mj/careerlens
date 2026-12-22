"""Backend-only Google Gemini API client wrapper with error classification."""

import logging

from fastapi import status
from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel

from app.core.config import Settings
from app.core.exceptions import AppException

logger = logging.getLogger("careerlens.ai")


class GeminiClientWrapper:
    """Thin, testable wrapper around the official google-genai SDK."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _get_client(self) -> genai.Client:
        api_key = self._settings.gemini_api_key.strip()
        if not api_key or api_key.startswith("replace-with-"):
            raise AppException(
                code="AI_NOT_CONFIGURED",
                message="Gemini API key is not configured on the backend server.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        timeout_ms = max(1000, int(self._settings.gemini_timeout_seconds * 1000))
        return genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=timeout_ms),
        )

    def generate_structured_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: type[BaseModel],
    ) -> str:
        """Call Gemini and return raw JSON text constrained to response_schema."""
        client = self._get_client()
        model_name = self._settings.gemini_model.strip() or "gemini-2.5-flash"

        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=0.1,
            response_mime_type="application/json",
            response_schema=response_schema,
        )

        try:
            response = client.models.generate_content(
                model=model_name,
                contents=user_prompt,
                config=config,
            )
        except TimeoutError as exc:
            logger.warning("gemini_timeout model=%s", model_name)
            raise AppException(
                code="AI_TIMEOUT",
                message="AI extraction timed out. Please retry.",
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            ) from exc
        except genai_errors.APIError as exc:
            self._raise_mapped_api_error(exc, model_name)
        except Exception as exc:
            msg = str(exc).lower()
            if "timeout" in msg or "timed out" in msg:
                logger.warning("gemini_timeout model=%s", model_name)
                raise AppException(
                    code="AI_TIMEOUT",
                    message="AI extraction timed out. Please retry.",
                    status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                ) from exc
            logger.warning("gemini_unexpected_error model=%s type=%s", model_name, type(exc).__name__)
            raise AppException(
                code="AI_PROVIDER_UNAVAILABLE",
                message="AI service is temporarily unavailable. Please retry.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            ) from exc

        text = (getattr(response, "text", None) or "").strip()
        if not text:
            raise AppException(
                code="AI_INVALID_STRUCTURED_OUTPUT",
                message="AI provider returned an empty response.",
                status_code=status.HTTP_502_BAD_GATEWAY,
            )
        return text

    @staticmethod
    def _raise_mapped_api_error(exc: genai_errors.APIError, model_name: str) -> None:
        code_num = getattr(exc, "code", None)
        msg_lower = str(exc).lower()

        if code_num == 429 or "resource_exhausted" in msg_lower or "quota" in msg_lower:
            logger.warning("gemini_quota_exceeded model=%s", model_name)
            raise AppException(
                code="AI_QUOTA_EXCEEDED",
                message="AI quota limit reached. Please try again later.",
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            ) from exc

        if code_num in (401, 403) or "api key" in msg_lower or "permission" in msg_lower:
            logger.error("gemini_credentials_error model=%s", model_name)
            raise AppException(
                code="AI_CREDENTIALS_INVALID",
                message="AI provider credentials are invalid or unauthorized.",
                status_code=status.HTTP_502_BAD_GATEWAY,
            ) from exc

        if code_num in (408, 504) or "timeout" in msg_lower:
            logger.warning("gemini_timeout model=%s", model_name)
            raise AppException(
                code="AI_TIMEOUT",
                message="AI extraction timed out. Please retry.",
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            ) from exc

        logger.warning("gemini_provider_error model=%s status=%s", model_name, code_num)
        raise AppException(
            code="AI_PROVIDER_UNAVAILABLE",
            message="AI provider experienced a temporary failure. Please retry.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc
