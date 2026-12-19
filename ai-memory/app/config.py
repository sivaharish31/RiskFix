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

        # Hindsight expands one retained fact into many world/observation pairs,
        # so a single recall can return 70+ near-duplicate memories. The full set
        # still goes into the prompt (answer quality depends on it); only the list
        # shown under the answer is trimmed, or the UI becomes a wall of noise.
        self.memory_display_limit: int = int(os.getenv("MEMORY_DISPLAY_LIMIT", "8"))
        self.memory_prompt_limit: int = int(os.getenv("MEMORY_PROMPT_LIMIT", "40"))

        # Browser origins allowed to call this service directly.
        #
        # Defaults to the two local Vite dev ports -- 5173, and 5174 which Vite
        # falls back to when 5173 is taken -- so a teammate can clone, run, and
        # have the frontend reach this service with no extra setup. A browser on
        # localhost is the developer's own frontend, so this grants nothing that
        # running the service locally did not already grant.
        #
        # In the shipped architecture only the Spring Boot backend calls this
        # service, server-to-server, and the Gemini/Hindsight keys live here. A
        # deployment must set ALLOWED_ORIGINS to its own frontend origin: exact
        # origins only, never "*". Setting it to an empty string disables CORS.
        self.allowed_origins: list[str] = [
            o.strip()
            for o in os.getenv(
                "ALLOWED_ORIGINS", "http://localhost:5173,http://localhost:5174"
            ).split(",")
            if o.strip()
        ]

        # ---- Mental model (Hindsight's self-updating narrative of the bank) ----
        self.mental_model_name: str = os.getenv(
            "MENTAL_MODEL_NAME", "Nexora compliance posture"
        )
        self.mental_model_query: str = os.getenv(
            "MENTAL_MODEL_QUERY",
            "What is Nexora Technologies' current compliance posture? Cover each "
            "control, whether its findings were remediated, and whether remediation "
            "was independently verified or only claimed.",
        )
        # Where the timeline snapshots live. Hindsight's own
        # get_mental_model_history returns [] on our plan, so the before/after has
        # to be recorded on our side; see mental_model.py.
        #
        # The default is per bank. The timeline is a file, not a bank, so two banks
        # sharing one file would interleave their snapshots and show one bank's
        # history under another's name. The original bank keeps the original file.
        default_snapshots = (
            "ai-memory/data/mental-model-snapshots.json"
            if self.hindsight_bank_id == "nexora-demo"
            else f"ai-memory/data/mental-model-snapshots-{self.hindsight_bank_id}.json"
        )
        self.snapshot_path: str = os.getenv("SNAPSHOT_PATH", default_snapshots)
        # How long a background refresh waits for Hindsight to regenerate the
        # narrative before giving up and snapshotting whatever is current.
        self.refresh_wait_s: float = float(os.getenv("REFRESH_WAIT_S", "75"))

        # One reflect call for the readiness briefing costs ~79k tokens and ~10s,
        # so the result is cached rather than rebuilt per page load.
        self.readiness_cache_s: float = float(os.getenv("READINESS_CACHE_S", "600"))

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
            "memoryDisplayLimit": self.memory_display_limit,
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
