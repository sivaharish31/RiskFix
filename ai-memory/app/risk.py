"""Evidence decay and remediation-trust scoring.

A finding can be recorded as remediated while the evidence for that remediation
was never independently verified. That gap is invisible in any single document,
and invisible to any per-document view: it only appears when several audit cycles
are held at once. It is also the failure that matters most in practice. In this
bank, BR-04's remediation was recorded in 2025, its evidence was never verified,
and the same control failed again in 2026 as FIND-007.

So the agent can flag the risk before the recurrence, which is the claim the
product is making.

DESIGN NOTE - why scope and score are structural, not read from status words:

The memories for one finding describe every moment in its life, so a single
finding's text can contain "IN PROGRESS", "VERIFIED", "OPEN" and "MISSING" all at
once - FIND-002 does, across its 16 memories. Picking "the status" out of that is
guesswork, and a compliance tool must not guess. Therefore:

  * Scope is structural. A finding is in scope only if a remediation cycle
    demonstrably happened: it carries kind:remediation memories, or it has
    findings in two or more audit years, meaning it was carried forward and
    worked on rather than merely raised. A finding first raised in the latest
    audit has nothing to distrust yet.
  * Evidence state is read from the memories that state it unambiguously -
    kind:policy and kind:evidence, which carry the enum value itself.
  * riskLevel comes from a fixed table, never from a model.
  * The reason sentence is assembled from those established facts. There is no
    model call here at all, so there is nothing to hallucinate, and the endpoint
    stays fast enough to render in a dashboard.
"""

from __future__ import annotations

import logging
import re
from collections import defaultdict
from datetime import datetime, timezone

from .config import settings
# Shared tag helpers. Same package, same tag scheme - duplicating them would mean
# two copies of the scheme to keep in step, which is worse than reaching in.
from .patterns import _fetch, _tag_value, _tag_values
from .models import (
    EvidenceStatus,
    MemoryItem,
    RemediationRisk,
    RemediationRiskResponse,
    RiskLevel,
)

log = logging.getLogger(__name__)

DEFAULT_STALE_AFTER_MONTHS = 12

# Evidence states that do not support a remediation claim, worst first. OUTDATED
# and PENDING_VERIFICATION both mean "nobody has confirmed this is true now".
_UNSUPPORTED = (
    EvidenceStatus.MISSING,
    EvidenceStatus.PENDING_VERIFICATION,
    EvidenceStatus.OUTDATED,
)


def _normalise(text: str) -> str:
    """Upper-case with underscores and runs of whitespace collapsed to one space.

    Memories state the same status both ways: policy memories carry the enum
    ("evidence is PENDING_VERIFICATION") while evidence memories write prose
    ("is pending verification"). Matching only the enum spelling silently misses
    the prose form, which is how an unverified control can read as fine.
    """
    return re.sub(r"[_\s]+", " ", text.upper())


def _status_in(text: str, status: EvidenceStatus) -> bool:
    return _normalise(status.value) in _normalise(text)


def _months_between(earlier: datetime, later: datetime) -> int:
    """Whole months from `earlier` to `later`, never negative."""
    months = (later.year - earlier.year) * 12 + (later.month - earlier.month)
    if later.day < earlier.day:
        months -= 1
    return max(months, 0)


def _evidence_by_control(
    policy: list[MemoryItem], evidence: list[MemoryItem]
) -> dict[str, EvidenceStatus]:
    """Current evidence state per control. Worst case wins.

    A control with one memory saying VERIFIED and another saying MISSING is not
    verified: something is unaccounted for. Resolving that to VERIFIED would hide
    exactly the gap this endpoint exists to surface.
    """
    worst: dict[str, EvidenceStatus] = {}
    for item in (*policy, *evidence):
        control = _tag_value(item, "control:")
        if not control:
            continue
        for status in (*_UNSUPPORTED, EvidenceStatus.VERIFIED):
            if not _status_in(item.text, status):
                continue
            current = worst.get(control)
            if current is None or (
                current is EvidenceStatus.VERIFIED and status is not EvidenceStatus.VERIFIED
            ):
                worst[control] = status
            break
    return worst


def _last_verified(evidence_for_finding: list[MemoryItem]) -> datetime | None:
    """When this finding's evidence was last recorded, if it ever was.

    Only meaningful once the control resolves to VERIFIED; the caller decides
    that. The date itself is the memory's own timestamp, which for an evidence
    memory is the date the evidence describes (Internal Audit's re-performance of
    the AC-01 review is stamped 2025-10-14, not the day it was ingested).
    """
    dates = [m.createdAt for m in evidence_for_finding if m.createdAt]
    return max(dates) if dates else None


def _reason(
    *,
    control: str,
    claimed: str | None,
    evidence: EvidenceStatus | None,
    months: int | None,
    stale_after: int,
    recurred_as: str | None,
) -> str:
    """One plain sentence, assembled from facts already established."""
    claim = {
        "REMEDIATED": "was recorded as remediated",
        "IN_PROGRESS": "has remediation recorded as in progress",
    }.get(claimed or "", "has a remediation recorded")

    if evidence is None:
        core = (
            f"This finding {claim}, but no evidence record exists for control "
            f"{control} at all, so the remediation has never been independently "
            "verified."
        )
    elif evidence is EvidenceStatus.MISSING:
        core = (
            f"This finding {claim}, but the evidence for control {control} is "
            "missing, so there is nothing to confirm the remediation took effect."
        )
    elif evidence is EvidenceStatus.PENDING_VERIFICATION:
        core = (
            f"This finding {claim}, but the evidence for control {control} is "
            "still pending verification, so the remediation is claimed rather "
            "than confirmed."
        )
    elif evidence is EvidenceStatus.OUTDATED:
        core = (
            f"This finding {claim}, but the evidence for control {control} is "
            "marked outdated, so it no longer shows the remediation holding."
        )
    elif months is not None and months > stale_after:
        core = (
            f"The remediation for control {control} was independently verified, "
            f"but that was {months} months ago, beyond the {stale_after}-month "
            "freshness window, so it no longer shows the control working today."
        )
    else:
        # Reached only when a recurrence is what put this entry on the list, and
        # the suffix below states it. Saying "failed again" here as well read as
        # a stutter.
        core = (
            f"The remediation for control {control} is independently verified and "
            "within the freshness window."
        )

    if recurred_as:
        core += f" Control {control} subsequently failed again as {recurred_as}."
    return core


def assess_remediation_risk(
    stale_after_months: int = DEFAULT_STALE_AFTER_MONTHS,
) -> RemediationRiskResponse:
    """Findings whose remediation the current evidence does not support."""
    now = datetime.now(tz=timezone.utc)
    empty = RemediationRiskResponse(
        generatedAt=now, staleAfterMonths=stale_after_months, atRisk=[]
    )

    findings = _fetch("kind:finding")
    if not findings:
        log.info("No finding memories in the bank; nothing to assess")
        return empty

    remediations = _fetch("kind:remediation")
    evidence_memories = _fetch("kind:evidence")
    policy_memories = _fetch("kind:policy")

    # finding code -> the facts we need about it
    control_of: dict[str, str] = {}
    years_of: dict[str, set[int]] = defaultdict(set)
    for item in findings:
        control = _tag_value(item, "control:")
        if not control:
            continue
        for code in _tag_values(item, "finding:"):
            control_of.setdefault(code, control)
            for raw_year in _tag_values(item, "year:"):
                if raw_year.isdigit():
                    years_of[code].add(int(raw_year))

    remediation_text: dict[str, list[str]] = defaultdict(list)
    for item in remediations:
        for code in _tag_values(item, "finding:"):
            remediation_text[code].append(item.text)

    evidence_of: dict[str, list[MemoryItem]] = defaultdict(list)
    for item in evidence_memories:
        for code in _tag_values(item, "finding:"):
            evidence_of[code].append(item)

    evidence_status = _evidence_by_control(policy_memories, evidence_memories)

    # Latest audit year per control, to resolve recurrence.
    latest_year_by_control: dict[str, int] = {}
    for code, control in control_of.items():
        if years_of[code]:
            latest = max(years_of[code])
            if latest > latest_year_by_control.get(control, 0):
                latest_year_by_control[control] = latest

    at_risk: list[RemediationRisk] = []
    for code, control in sorted(control_of.items()):
        years = years_of[code]
        claimed_text = " ".join(remediation_text.get(code, []))

        # Structural scope: a remediation cycle demonstrably happened.
        has_remediation = bool(claimed_text)
        carried_forward = len(years) >= 2
        if not (has_remediation or carried_forward):
            continue

        if has_remediation and _status_in(claimed_text, EvidenceStatus.VERIFIED):
            claimed = "REMEDIATED"
        elif has_remediation and "REMEDIATED" in _normalise(claimed_text):
            claimed = "REMEDIATED"
        else:
            claimed = "IN_PROGRESS"

        status = evidence_status.get(control)

        verified_at = None
        months = None
        if status is EvidenceStatus.VERIFIED:
            verified_at = _last_verified(evidence_of.get(code, []))
            if verified_at is not None:
                months = _months_between(verified_at, now)

        # Did this control fail again after this finding's last audit year?
        recurred_as = None
        own_latest = max(years) if years else 0
        for other, other_control in control_of.items():
            if other == code or other_control != control:
                continue
            other_years = years_of[other]
            if other_years and max(other_years) > own_latest:
                recurred_as = other if recurred_as is None else min(recurred_as, other)

        # The scoring table. Nothing below is inferred by a model.
        if status is None:
            level = RiskLevel.HIGH
        elif status in _UNSUPPORTED:
            level = RiskLevel.HIGH
        elif months is not None and months > stale_after_months:
            level = RiskLevel.MEDIUM
        elif recurred_as:
            level = RiskLevel.MEDIUM
        else:
            # Verified, current, and the control has not failed again. Nothing
            # to distrust, so it is not listed at all.
            continue

        at_risk.append(
            RemediationRisk(
                findingCode=code,
                controlCode=control,
                claimedStatus=claimed,
                evidenceStatus=status,
                lastVerifiedAt=verified_at,
                monthsSinceVerified=months,
                riskLevel=level,
                reason=_reason(
                    control=control,
                    claimed=claimed,
                    evidence=status,
                    months=months,
                    stale_after=stale_after_months,
                    recurred_as=recurred_as,
                ),
                recurredAs=recurred_as,
            )
        )

    # Worst first, then a recurrence ahead of a quiet one, then by code so the
    # order is stable between calls.
    order = {RiskLevel.HIGH: 0, RiskLevel.MEDIUM: 1, RiskLevel.LOW: 2}
    at_risk.sort(key=lambda r: (order[r.riskLevel], r.recurredAs is None, r.findingCode))

    log.info(
        "Remediation risk: %d findings known, %d at risk (stale_after=%dm) | %s",
        len(control_of),
        len(at_risk),
        stale_after_months,
        ", ".join(f"{r.findingCode}={r.riskLevel.value}" for r in at_risk) or "none",
    )
    return RemediationRiskResponse(
        generatedAt=now, staleAfterMonths=stale_after_months, atRisk=at_risk
    )
