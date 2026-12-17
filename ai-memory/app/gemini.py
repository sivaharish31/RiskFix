"""Gemini client wrapper.

Used for two jobs: structured extraction from document text, and answer synthesis
over recalled memories + current records.

TODO(member-3): the google-genai call shape below is written from the current SDK
(`from google import genai`, `client.models.generate_content(...)`). Confirm it
against the installed version at T+1:00 before switching STUB_EXTRACTION off.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from .config import settings

log = logging.getLogger(__name__)

try:  # pragma: no cover - import guard
    from google import genai  # type: ignore

    GENAI_AVAILABLE = True
except Exception:  # noqa: BLE001
    genai = None  # type: ignore[assignment]
    GENAI_AVAILABLE = False


class GeminiError(RuntimeError):
    """Raised when Gemini cannot produce a usable response."""

    def __init__(self, message: str, *, retryable: bool = True) -> None:
        super().__init__(message)
        self.retryable = retryable


_client: Any | None = None


def get_client() -> Any | None:
    global _client
    if _client is not None:
        return _client
    if not GENAI_AVAILABLE or not settings.gemini_api_key:
        return None
    try:
        _client = genai.Client(api_key=settings.gemini_api_key)  # type: ignore[union-attr]
    except Exception:  # noqa: BLE001
        log.exception("Could not construct the Gemini client")
        return None
    return _client


def generate_text(prompt: str) -> str:
    """Plain text generation."""
    client = get_client()
    if client is None:
        raise GeminiError("Gemini is not configured", retryable=False)
    try:
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=prompt,
        )
    except Exception as exc:  # noqa: BLE001
        raise GeminiError(f"Gemini request failed: {exc}") from exc

    text = getattr(response, "text", None)
    if not text:
        raise GeminiError("Gemini returned an empty response")
    return text.strip()


def _strip_code_fence(raw: str) -> str:
    """Models sometimes wrap JSON in a markdown fence even when asked not to."""
    text = raw.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1]
        if text.rstrip().endswith("```"):
            text = text.rstrip()[:-3]
    return text.strip()


def generate_json(prompt: str, *, schema: dict[str, Any] | None = None) -> Any:
    """Structured generation with one repair attempt.

    The brief explicitly asks that the agent handle function-calling / structured
    output errors, so this does not fail on the first bad parse: it asks the model
    to repair its own output once, then gives up cleanly.
    """
    client = get_client()
    if client is None:
        raise GeminiError("Gemini is not configured", retryable=False)

    config: dict[str, Any] = {"response_mime_type": "application/json"}
    if schema:
        config["response_schema"] = schema

    def _call(contents: str) -> str:
        try:
            response = client.models.generate_content(
                model=settings.gemini_model,
                contents=contents,
                config=config,
            )
        except Exception as exc:  # noqa: BLE001
            raise GeminiError(f"Gemini request failed: {exc}") from exc
        text = getattr(response, "text", None)
        if not text:
            raise GeminiError("Gemini returned an empty response")
        return _strip_code_fence(text)

    raw = _call(prompt)
    try:
        return json.loads(raw)
    except json.JSONDecodeError as first_error:
        log.warning("Gemini returned invalid JSON; attempting one repair pass")
        repair_prompt = (
            "The following text was supposed to be valid JSON but failed to parse "
            f"with error: {first_error}\n\n"
            "Return ONLY the corrected, valid JSON. No explanation, no markdown fence.\n\n"
            f"{raw}"
        )
        repaired = _call(repair_prompt)
        try:
            return json.loads(repaired)
        except json.JSONDecodeError as second_error:
            raise GeminiError(
                f"Gemini produced invalid JSON twice: {second_error}"
            ) from second_error


def gemini_reachable() -> bool:
    """Non-throwing probe for /health. Does not spend a token."""
    return get_client() is not None
