"""Recurring-finding detection across audit years.

This is the clearest "the agent improves over time" signal in the product: a control
that failed in 2024 and fails again in 2026 is a pattern no single document states,
and one that only exists because the agent remembered the earlier audit.

DESIGN NOTE — why this is deterministic, not LLM-inferred:
A compliance tool must not hallucinate a pattern. Whether a control has findings in
two different audit years is a fact derivable from the memory tags, so it is computed,
not asked. Gemini is used only afterwards, to write a sentence about a pattern that
has already been established, from the memories that established it. If Gemini is
unavailable the pattern still stands with a deterministic summary.

Tags are the grouping key rather than metadata: every memory carries the full tag set,
whereas Hindsight propagates metadata unevenly across the world/observation pairs it
derives from one retained item.
"""

from __future__ import annotations

import logging
import re
from collections import defaultdict

from .config import settings
from .gemini import GeminiError, generate_text
from .memory import dedupe_memories, get_client, list_item_to_memory, MemoryUnavailableError
from .models import (
    EvidenceStatus,
    MemoryItem,
    RecurringFinding,
    RecurringResponse,
    Severity,
)

log = logging.getLogger(__name__)

MAX_SUPPORTING_MEMORIES = 4
SEVERITY_ORDER = {
    Severity.LOW: 1,
    Severity.MEDIUM: 2,
    Severity.HIGH: 3,
    Severity.CRITICAL: 4,
}

# Word-boundary match, so "ALLOW" does not read as LOW and "raised from HIGH to
# CRITICAL" yields CRITICAL rather than whichever term appears first.
_SEVERITY_RE = re.compile(
    r"\b(" + "|".join(s.value for s in Severity) + r")\b", re.IGNORECASE
)


def severities_in(text: str) -> set[Severity]:
    """Every severity term stated in a memory, as whole words."""
    found: set[Severity] = set()
    for match in _SEVERITY_RE.finditer(text):
        try:
            found.add(Severity(match.group(1).upper()))
        except ValueError:
            continue
    return found


NARRATIVE_PROMPT = """\
You are a compliance analyst. Write ONE sentence (max 40 words) describing a recurring
audit finding, using only the facts given. Do not add detail that is not here. Do not
speculate about cause or risk beyond what the records state.

Control: {control}
Audit years with findings: {years}
Finding identifiers: {codes}
Current evidence state: {evidence}

Supporting records from memory:
{memories}

Sentence:"""


def _tag_value(item: MemoryItem, prefix: str) -> str | None:
    for tag in item.tags:
        if tag.startswith(prefix):
            return tag.split(":", 1)[1]
    return None


def _tag_values(item: MemoryItem, prefix: str) -> list[str]:
    return [t.split(":", 1)[1] for t in item.tags if t.startswith(prefix)]


def normalise_status_text(text: str) -> str:
    """Upper-case with underscores and runs of whitespace collapsed to one space.

    Memories state the same status both ways: policy memories carry the enum
    ("PENDING_VERIFICATION") while evidence memories write prose ("pending
    verification"). Matching only the enum spelling silently misses the prose
    form, which is how an unverified control can read as fine.
    """
    return re.sub(r"[_\s]+", " ", text.upper())


# Evidence states that do not support a remediation claim, worst first. OUTDATED
# and PENDING_VERIFICATION both mean "nobody has confirmed this is true now".
_UNSUPPORTED = (
    EvidenceStatus.MISSING,
    EvidenceStatus.PENDING_VERIFICATION,
    EvidenceStatus.OUTDATED,
)


def _status_in(text: str, status: EvidenceStatus) -> bool:
    return normalise_status_text(status.value) in normalise_status_text(text)


def evidence_by_control(
    policy: list[MemoryItem], evidence: list[MemoryItem]
) -> dict[str, EvidenceStatus]:
    """Current evidence state per control: the latest audit year wins, worst case within it.

    Two rules, applied in this order:

      1. Within one audit year, worst case wins. A control with one memory saying
         VERIFIED and another saying MISSING in the same cycle is not verified:
         something is unaccounted for, and resolving it to VERIFIED would hide exactly
         the gap this exists to surface.
      2. A later year supersedes an earlier one. A retest in 2027 that VERIFIED a control
         that was MISSING in 2026 is the agent changing its mind on new evidence, and
         the dashboards must show that, not stay on the old verdict forever. Before this
         rule, a single old MISSING could never be cleared by anything.

    The year comes from each memory's own date (the audit period or the observation
    date, which ingestion stamps on every memory). Memories that are all stamped the
    same year, as in banks built before dates were set, behave exactly as the old rule.
    """
    best: dict[str, tuple[int, EvidenceStatus]] = {}
    for item in (*policy, *evidence):
        control = _tag_value(item, "control:")
        if not control:
            continue
        # The tag is what the document stated; the text scan is the fallback for banks
        # built before the tag existed. Hindsight rewrites retained text into its own
        # facts and can drop the status word, so a 2027 "verified" can vanish from the
        # text while the tag survives.
        tagged = _tag_value(item, "evidence:")
        status = next((st for st in EvidenceStatus if st.value == tagged), None) if tagged else None
        if status is None:
            status = next(
                (st for st in (*_UNSUPPORTED, EvidenceStatus.VERIFIED) if _status_in(item.text, st)),
                None,
            )
        if status is None:
            continue
        year = item.createdAt.year
        current = best.get(control)
        if current is None or year > current[0]:
            best[control] = (year, status)
        elif year == current[0] and current[1] is EvidenceStatus.VERIFIED and status is not EvidenceStatus.VERIFIED:
            best[control] = (year, status)
    return {control: status for control, (_year, status) in best.items()}


def _fetch(tag: str, limit: int = 300) -> list[MemoryItem]:
    """Fetch memories carrying a tag.

    Returns [] only when the bank genuinely holds none. If Hindsight cannot be
    read at all it raises MemoryUnavailableError, so an outage is never mistaken
    for "no findings" and reported as a reassuring empty success.
    """
    client = get_client()
    if client is None:
        raise MemoryUnavailableError("Hindsight client is not configured")
    try:
        response = client.list_memories(
            bank_id=settings.hindsight_bank_id,
            tags=[tag],
            tags_match="any",
            limit=limit,
        )
    except Exception:  # noqa: BLE001
        log.exception("list_memories failed for tag %s", tag)
        raise MemoryUnavailableError(f"Hindsight list_memories failed for {tag}") from None
    items = [list_item_to_memory(i) for i in (getattr(response, "items", None) or [])]
    return [i for i in items if i.text]


def _severity_trend(by_year: dict[int, set[Severity]]) -> str | None:
    """Describe how severity moved across years, e.g. 'HIGH -> CRITICAL'."""
    points: list[tuple[int, Severity]] = []
    for year in sorted(by_year):
        severities = by_year[year]
        if not severities:
            continue
        worst = max(severities, key=lambda s: SEVERITY_ORDER.get(s, 0))
        points.append((year, worst))
    if len(points) < 2:
        return None
    if points[0][1] == points[-1][1]:
        return f"{points[0][1].value} (unchanged)"
    return " -> ".join(severity.value for _, severity in points)


def _narrative(
    control: str,
    years: list[int],
    codes: list[str],
    evidence: EvidenceStatus | None,
    memories: list[MemoryItem],
) -> str:
    """Deterministic summary, upgraded to a written one when Gemini is available."""
    span = ", ".join(str(y) for y in years)
    fallback = (
        f"Control {control} has findings in {len(years)} separate audit years "
        f"({span}): {', '.join(codes)}."
        + (f" Evidence is currently {evidence.value}." if evidence else "")
    )
    if not settings.gemini_configured or not memories:
        return fallback
    try:
        return generate_text(
            NARRATIVE_PROMPT.format(
                control=control,
                years=span,
                codes=", ".join(codes) or "unknown",
                evidence=evidence.value if evidence else "not recorded",
                memories="\n".join(f"- {m.text}" for m in memories),
            )
        ).strip().strip('"')
    except GeminiError:
        log.warning("Narrative generation failed for %s; using the factual summary", control)
        return fallback


def detect_recurring_findings(min_years: int = 2) -> RecurringResponse:
    """Find controls that failed again, not controls being tracked.

    Two conditions, both required:
      * findings in `min_years` or more distinct audit years, AND
      * two or more distinct finding codes.

    The second condition is the one that matters. A remediation report restates the
    same finding code for the prior year's issue, so years alone would flag every
    tracked finding as recurring. A genuinely recurring control has a NEW identifier
    raised against it in a later cycle - BR-04 failing as FIND-002 in 2024 and again
    as FIND-007 in 2026 is a pattern; FIND-001 being followed up in 2025 is not.
    """
    finding_memories = _fetch("kind:finding")
    if not finding_memories:
        log.info("No finding memories in the bank; nothing to analyse")
        return RecurringResponse(
            patterns=[], auditYearsCovered=[], controlsWithFindings=0
        )

    years_by_control: dict[str, set[int]] = defaultdict(set)
    codes_by_control: dict[str, set[str]] = defaultdict(set)
    memories_by_control: dict[str, list[MemoryItem]] = defaultdict(list)
    severity_by_control_year: dict[str, dict[int, set[Severity]]] = defaultdict(
        lambda: defaultdict(set)
    )
    all_years: set[int] = set()

    for item in finding_memories:
        control = _tag_value(item, "control:")
        if not control:
            continue
        memories_by_control[control].append(item)
        for code in _tag_values(item, "finding:"):
            codes_by_control[control].add(code)
        for raw_year in _tag_values(item, "year:"):
            if not raw_year.isdigit():
                continue
            year = int(raw_year)
            years_by_control[control].add(year)
            all_years.add(year)
            # Severity lives in metadata, which Hindsight propagates unevenly,
            # so read it from the memory text, which always carries it. Collect
            # every term stated; _severity_trend takes the worst per year.
            severity_by_control_year[control][year] |= severities_in(item.text)

    # Current evidence state per control, from policy and evidence memories.
    evidence_state = evidence_by_control(_fetch("kind:policy"), _fetch("kind:evidence"))

    patterns: list[RecurringFinding] = []
    for control, years in years_by_control.items():
        codes_for_control = codes_by_control[control]
        if len(years) < min_years or len(codes_for_control) < 2:
            continue
        ordered_years = sorted(years)
        codes = sorted(codes_by_control[control])
        supporting = dedupe_memories(memories_by_control[control])[
            :MAX_SUPPORTING_MEMORIES
        ]
        evidence = evidence_state.get(control)
        patterns.append(
            RecurringFinding(
                controlCode=control,
                auditYears=ordered_years,
                findingCodes=codes,
                occurrences=len(ordered_years),
                severityTrend=_severity_trend(severity_by_control_year[control]),
                latestEvidenceStatus=evidence,
                summary=_narrative(control, ordered_years, codes, evidence, supporting),
                supportingMemories=supporting,
            )
        )

    # Most years first, then most finding codes: the worst repeat offender leads.
    patterns.sort(key=lambda p: (p.occurrences, len(p.findingCodes)), reverse=True)

    log.info(
        "Recurring detection: %d controls with findings across years %s -> %d recurring",
        len(years_by_control),
        sorted(all_years),
        len(patterns),
    )
    return RecurringResponse(
        patterns=patterns,
        auditYearsCovered=sorted(all_years),
        controlsWithFindings=len(years_by_control),
    )
