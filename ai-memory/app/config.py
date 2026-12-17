"""Configuration for the RiskFix AI & Memory service.

Every value comes from the environment. Nothing is hardcoded and no key is ever
logged or returned in an API response.
"""

from __future__ import annotations

import os
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv()


def _flag(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


class Settings:
    """Runtime settings, read once at import."""

    def __init__(self) -> None:
        # --- Hindsight (persistent agent memory) ---
        # Cloud: https://api.hindsight.ai   Self-hosted: http://localhost:8888
        self.hindsight_base_url: str = os.getenv(
            "HINDSIGHT_BASE_URL", "https://api.hindsight.ai"
        ).rstrip("/")
        self.hindsight_api_key: str | None = os.getenv("HINDSIGHT_API_KEY") or None
        self.hindsight_bank_id: str = os.getenv("HINDSIGHT_BANK_ID", "nexora-demo")

        # --- Gemini (extraction + answer synthesis) ---
        self.gemini_api_key: str | None = os.getenv("GEMINI_API_KEY") or None
        self.gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

        # --- Service behaviour ---
        # STUB_MODE lets the backend integrate against contract-shaped responses
        # before the real Gemini and Hindsight logic lands. Turn it off per-feature
        # as each one becomes real.
        self.stub_extraction: bool = _flag("STUB_EXTRACTION", True)
        self.stub_memory: bool = _flag("STUB_MEMORY", True)
        self.stub_answer: bool = _flag("STUB_ANSWER", True)

        self.demo_tag: str = "demo:true"
        self.request_timeout_s: float = float(os.getenv("REQUEST_TIMEOUT_S", "20"))

    @property
    def hindsight_configured(self) -> bool:
        return bool(self.hindsight_api_key) or "localhost" in self.hindsight_base_url

    @property
    def gemini_configured(self) -> bool:
        return bool(self.gemini_api_key)

    def safe_summary(self) -> dict[str, object]:
        """Config snapshot with no secrets in it — safe to return from /health."""
        return {
            "hindsightBaseUrl": self.hindsight_base_url,
            "bankId": self.hindsight_bank_id,
            "geminiModel": self.gemini_model,
            "stubs": {
                "extraction": self.stub_extraction,
                "memory": self.stub_memory,
                "answer": self.stub_answer,
            },
        }


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
