"""Audit-readiness briefing, built with Hindsight `reflect`.

`reflect` is a different operation from `recall`: it synthesises across the whole
bank rather than retrieving from it, and it returns `based_on` provenance so each
claim can be traced back to the memories that produced it.

MEASURED AGAINST THE LIVE BANK -- the two findings that shaped this module:

1. `based_on` is a DICT, not a list: {directives, memories, mental_models}. Only
   the `memories` list maps to our MemoryItem; a mental-model entry carries just
   {id, text, context} with no tags and no dates, so it is not usable provenance.

2. `exclude_mental_models` decides whether there is any provenance at all. Once a
   mental model exists in the bank, reflect answers from it by preference and
   cites nothing else:

       exclude_mental_models=False   0 memories, 1 mental model,  2 controls,  5.0s,  19.7k tokens
       exclude_mental_models=True  133 memories, 0 mental models, 3 controls, 10.4s,  79.3k tokens

   The cheaper call is the worse one. It leaves `basedOn` empty, which breaks the
   promise the briefing makes, and it misses a control. So we exclude the mental
   model deliberately and pay for it -- then cache the result, because 79k tokens
   per page load is not something to spend twice.

riskLevel, rationale and evidenceGap come from reflect under a response schema.
predictedRecurrence does NOT: it is derived from the recurring-finding detection
and the control's current evidence state, because a prediction a model was simply
asked to make is exactly the kind of claim a compliance tool must not publish.
"""

from __future__ import annotations

import logging
import re
import time
from datetime import datetime, timezone
from typing import Any

from .config import settings
from .memory import _recall_result_to_item, dedupe_memories, get_client
from .models import (
    EvidenceStatus,
    MemoryItem,
    ReadinessControl,
    ReadinessResponse,
    RiskLevel,
)
from .patterns import detect_recurring_findings

log = logging.getLogger(__name__)

# `basedOn` is rendered as chips under the briefing. Reflect cited 133 memories
# for three controls; all of them would be a wall, so prefer the ones tagged with
# a control the briefing actually names and cap the rest.
MAX_BASED_ON = 12

RESPONSE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "summary": {"type": "string"},
        "controls": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "controlCode": {"type": "string"},
                    "riskLevel": {"type": "string", "enum": ["HIGH", "MEDIUM", "LOW"]},
                    "rationale": {"type": "string"},
                    "evidenceGap": {"type": "string"},
                },
                "required": ["controlCode", "riskLevel", "rationale", "evidenceGap"],
            },
        },
    },
    "required": ["summary", "controls"],
}

QUERY = (
    "Going into the {year} audit of Nexora Technologies, which controls are most at "
    "risk of failing, and why? For each one, state the specific evidence gap in plain "
    "prose. Use only what the records show: do not invent findings, controls, dates or "
    "evidence, and do not speculate beyond what is recorded."
)

# target year -> (briefing, monotonic time it was built)
_cache: dict[int, tuple[ReadinessResponse, float]] = {}


def _strip_markdown(text: str) -> str:
    """Flatten markdown to prose.

    Only used on the fallback path. Reflect's `text` is markdown -- it came back
    with ### headings and ** emphasis -- and `summary` is rendered as plain text,
    so the asterisks would show up literally.
    """
    text = re.sub(r"^#{1,6}\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)", r"\1", text)
    text = re.sub(r"^\s*[-*+]\s+", "", text, flags=re.MULTILINE)
    return re.sub(r"\n{2,}", " ", text).replace("\n", " ").strip()


def _based_on_memories(based_on: Any) -> list[Any]:
    """Pull the `memories` list out of reflect's based_on, whatever its form."""
    if based_on is None:
        return []
    if isinstance(based_on, dict):
        return list(based_on.get("memories") or [])
    return list(getattr(based_on, "memories", None) or [])


def _provenance(based_on: Any, control_codes: set[str]) -> list[MemoryItem]:
    """Deduped memories behind the briefing, the relevant ones first."""
    items = [_recall_result_to_item(m) for m in _based_on_memories(based_on)]
    items = dedupe_memories([i for i in items if i.text])

    wanted = {f"control:{code}" for code in control_codes}
    relevant = [i for i in items if wanted & set(i.tags)]
    rest = [i for i in items if not (wanted & set(i.tags))]
    return (relevant + rest)[:MAX_BASED_ON]


def _recurrence_flags() -> dict[str, bool]:
    """Which controls should be expected to fail again, derived not asked.

    True when a control has genuinely recurred AND its evidence does not currently
    support the remediation. A control that recurred but is now independently
    verified has been dealt with, so predicting another failure would be alarmism.
    """
    flags: dict[str, bool] = {}
    try:
        recurring = detect_recurring_findings(min_years=2)
    except Exception:  # noqa: BLE001
        log.exception("Recurrence detection failed; predictedRecurrence stays false")
        return flags
    for pattern in recurring.patterns:
        unsupported = pattern.latestEvidenceStatus is not EvidenceStatus.VERIFIED
        flags[pattern.controlCode] = unsupported
    return flags


def _fallback(target_year: int, text: str, based_on: Any, reason: str) -> ReadinessResponse:
    """A briefing with no structured controls, rather than no briefing at all."""
    log.warning("Readiness fell back to prose for %d: %s", target_year, reason)
    return ReadinessResponse(
        targetYear=target_year,
        summary=_strip_markdown(text) if text else "",
        controls=[],
        basedOn=_provenance(based_on, set()),
        generatedAt=datetime.now(tz=timezone.utc),
    )


def build_readiness(target_year: int) -> ReadinessResponse:
    """Which controls are most at risk going into `target_year`, and why."""
    cached = _cache.get(target_year)
    if cached and (time.monotonic() - cached[1]) < settings.readiness_cache_s:
        log.info("Readiness for %d served from cache", target_year)
        return cached[0]

    client = get_client()
    if client is None:
        return ReadinessResponse(
            targetYear=target_year,
            summary="",
            controls=[],
            basedOn=[],
            generatedAt=datetime.now(tz=timezone.utc),
        )

    started = time.perf_counter()
    try:
        raw = client.reflect(
            bank_id=settings.hindsight_bank_id,
            query=QUERY.format(year=target_year),
            budget="mid",
            response_schema=RESPONSE_SCHEMA,
            tags=[settings.demo_tag],
            tags_match="any",
            include_facts=True,
            # See the module docstring: without this, reflect answers from the
            # mental model and cites no memories, leaving basedOn empty.
            exclude_mental_models=True,
        )
    except Exception:  # noqa: BLE001
        log.exception("reflect failed for readiness %d", target_year)
        return ReadinessResponse(
            targetYear=target_year,
            summary="",
            controls=[],
            basedOn=[],
            generatedAt=datetime.now(tz=timezone.utc),
        )

    data = raw.model_dump(mode="json") if hasattr(raw, "model_dump") else {}
    based_on = getattr(raw, "based_on", None) or data.get("based_on")
    structured = data.get("structured_output")
    schema_error = data.get("structured_output_error")
    text = data.get("text") or ""

    if schema_error or not isinstance(structured, dict):
        return _fallback(
            target_year, text, based_on, schema_error or "no structured output"
        )

    recurrence = _recurrence_flags()
    controls: list[ReadinessControl] = []
    for entry in structured.get("controls") or []:
        code = str(entry.get("controlCode") or "").strip()
        if not code:
            continue
        try:
            level = RiskLevel(str(entry.get("riskLevel", "")).upper())
        except ValueError:
            # The schema constrains this, but a value we cannot read is not a
            # reason to drop a control the briefing names.
            level = RiskLevel.MEDIUM
        controls.append(
            ReadinessControl(
                controlCode=code,
                riskLevel=level,
                rationale=str(entry.get("rationale") or "").strip(),
                evidenceGap=str(entry.get("evidenceGap") or "").strip(),
                predictedRecurrence=recurrence.get(code, False),
            )
        )

    order = {RiskLevel.HIGH: 0, RiskLevel.MEDIUM: 1, RiskLevel.LOW: 2}
    controls.sort(key=lambda c: (order[c.riskLevel], not c.predictedRecurrence, c.controlCode))

    summary = str(structured.get("summary") or "").strip() or _strip_markdown(text)
    briefing = ReadinessResponse(
        targetYear=target_year,
        summary=summary,
        controls=controls,
        basedOn=_provenance(based_on, {c.controlCode for c in controls}),
        generatedAt=datetime.now(tz=timezone.utc),
    )

    _cache[target_year] = (briefing, time.monotonic())
    log.info(
        "Readiness %d built in %.1fs | %d controls (%s) | %d supporting memories",
        target_year,
        time.perf_counter() - started,
        len(controls),
        ", ".join(f"{c.controlCode}={c.riskLevel.value}" for c in controls) or "none",
        len(briefing.basedOn),
    )
    return briefing
