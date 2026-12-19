"""Memory ingestion — turns extracted compliance data into Hindsight memories.

Design notes that matter for the score:
  * `content` must be a self-contained sentence. A memory that only makes sense
    beside its original row is useless at recall time.
  * `document_id` makes retain an upsert, so re-uploading a document updates its
    memories instead of duplicating them. It is keyed on the filename, not the
    backend's per-upload id: see document_ref.
  * Findings and remediation are `experience`; policy statements are `world`;
    evidence checks are `observation`.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone

from .config import settings
from .memory import build_tags, retain_memory
from .models import (
    ExtractedControl,
    ExtractedEvidence,
    ExtractedFinding,
    RetainRequest,
    RetainResponse,
)
from .stubs import stub_memories

log = logging.getLogger(__name__)

ORG = "Nexora Technologies"


def _audit_period_end(audit_year: int | None) -> datetime | None:
    """Timestamp a finding at the close of its audit year.

    Hindsight otherwise stamps every memory with today's date, which makes a 2024
    finding look like it happened during the demo and breaks temporal recall and
    recurring-finding detection across years.
    """
    if not audit_year or audit_year < 1990 or audit_year > 2100:
        return None
    return datetime(audit_year, 12, 31, tzinfo=timezone.utc)


def _document_period(request: RetainRequest) -> datetime | None:
    """The audit period a document belongs to, for memories that carry no date of their own.

    A control or an evidence note often states no date. Left alone, Hindsight stamps it
    with today, so the mental model reports a 2024 control as "verified as of today" and
    contradicts the risk module. The latest audit year among the document's findings is
    the best evidence of its period; failing that, a year in the filename (for example
    nexora-audit-2024.pdf). With neither, return None rather than guess.
    """
    years = [f.auditYear for f in request.findings if f.auditYear]
    if years:
        return _audit_period_end(max(years))
    match = re.search(r"(?<!\d)(19[9]\d|20\d\d)(?!\d)", request.filename or "")
    return _audit_period_end(int(match.group(1))) if match else None


def _finding_sentence(finding: ExtractedFinding) -> str:
    year = f"the {finding.auditYear} " if finding.auditYear else "an "
    parts = [
        f"In {year}{ORG} audit, {finding.code} found: {finding.effective_title()}."
    ]
    if finding.description:
        parts.append(finding.description)
    if finding.controlCode:
        parts.append(f"It relates to control {finding.controlCode}.")
    if finding.severity:
        parts.append(f"Severity was recorded as {finding.severity.value}.")
    if finding.status:
        parts.append(f"Its recorded status is {finding.status.value}.")
    return " ".join(parts)


def _control_sentence(control: ExtractedControl) -> str:
    parts = [f"{ORG} operates control {control.code}: {control.name}."]
    if control.status:
        parts.append(f"The control status is {control.status.value}.")
    if control.evidenceStatus:
        parts.append(f"Its evidence is {control.evidenceStatus.value}.")
    if control.lastReviewedAt:
        parts.append(f"It was last reviewed on {control.lastReviewedAt.date()}.")
    return " ".join(parts)


def _evidence_sentence(evidence: ExtractedEvidence) -> str:
    subject = evidence.controlCode or evidence.findingCode or "an unspecified control"
    parts = [f"Evidence observed for {subject}: {evidence.description}"]
    if evidence.evidenceStatus:
        parts.append(f"Verification state: {evidence.evidenceStatus.value}.")
    if evidence.observedAt:
        parts.append(f"Observed on {evidence.observedAt.date()}.")
    return " ".join(parts)


def document_ref(filename: str) -> str:
    """The stable key every memory from one document hangs off.

    WHY the filename and not the backend's document id: the backend numbers every
    upload afresh, so the same file uploaded twice arrived as doc:33 and doc:38, and
    Hindsight (which upserts on document_id, measured: the same id replaces a
    memory, even with changed content, while a different id stores a duplicate)
    kept both. The bank grew 133 to 151 memories across one afternoon of re-seeds.
    Keying on the filename makes a re-upload replace its own memories, so a demo
    reset resets instead of piling up.

    Case and surrounding whitespace are ignored. Two different files with the same
    name would collide, which for audit reports means a revised version of the same
    report, and replacing it is the right outcome.
    """
    return "doc:" + " ".join(filename.strip().lower().split())


def retain_document(request: RetainRequest) -> RetainResponse:
    """Write every extracted item from one document into Hindsight."""
    if settings.stub_memory:
        log.info("STUB_MEMORY is on; not writing to Hindsight for %s", request.filename)
        stubs = stub_memories()
        return RetainResponse(
            memoriesWritten=len(stubs), memoryIds=[item.id for item in stubs]
        )

    memory_ids: list[str] = []
    doc_ref = document_ref(request.filename)
    period = _document_period(request)

    for finding in request.findings:
        memory_id = retain_memory(
            content=_finding_sentence(finding),
            tags=build_tags(
                finding_code=finding.code,
                control_code=finding.controlCode,
                audit_year=finding.auditYear,
                kind="remediation" if finding.status and finding.status.value in {"REMEDIATED", "VERIFIED"} else "finding",
            ),
            metadata={
                "severity": finding.severity.value if finding.severity else "",
                "status": finding.status.value if finding.status else "",
                "auditYear": str(finding.auditYear or ""),
                "sourceFilename": request.filename,
                "backendDocumentId": str(request.documentId),
                "findingCode": finding.code,
            },
            document_id=f"{doc_ref}:finding:{finding.code}",
            context=f"Audit finding extracted from {request.filename}",
            timestamp=_audit_period_end(finding.auditYear),
        )
        if memory_id:
            memory_ids.append(memory_id)

    for control in request.controls:
        memory_id = retain_memory(
            content=_control_sentence(control),
            tags=build_tags(
                control_code=control.code,
                kind="policy",
                evidence_status=control.evidenceStatus.value if control.evidenceStatus else None,
            ),
            metadata={
                "evidenceStatus": control.evidenceStatus.value if control.evidenceStatus else "",
                "sourceFilename": request.filename,
                "backendDocumentId": str(request.documentId),
                "controlCode": control.code,
            },
            document_id=f"{doc_ref}:control:{control.code}",
            context=f"Control definition extracted from {request.filename}",
            timestamp=control.lastReviewedAt or period,
        )
        if memory_id:
            memory_ids.append(memory_id)

    seen_evidence: dict[str, int] = {}
    for evidence in request.evidence:
        evidence_key = f"{evidence.controlCode or '-'}:{evidence.findingCode or '-'}"
        # Two observations about the same control and finding in one document get
        # a counter; a lone one keeps the bare key, so it stays stable between runs.
        seen_evidence[evidence_key] = seen_evidence.get(evidence_key, 0) + 1
        if seen_evidence[evidence_key] > 1:
            evidence_key += f":{seen_evidence[evidence_key]}"
        memory_id = retain_memory(
            content=_evidence_sentence(evidence),
            tags=build_tags(
                finding_code=evidence.findingCode,
                control_code=evidence.controlCode,
                kind="evidence",
                evidence_status=evidence.evidenceStatus.value if evidence.evidenceStatus else None,
            ),
            metadata={
                "evidenceStatus": evidence.evidenceStatus.value if evidence.evidenceStatus else "",
                "sourceFilename": request.filename,
                "backendDocumentId": str(request.documentId),
            },
            document_id=f"{doc_ref}:evidence:{evidence_key}",
            context=f"Evidence observation extracted from {request.filename}",
            timestamp=evidence.observedAt or period,
        )
        if memory_id:
            memory_ids.append(memory_id)

    submitted = len(request.findings) + len(request.controls) + len(request.evidence)
    if submitted and not memory_ids:
        # Every write failed. The upload still returns 200 with
        # memoriesWritten: 0, so without this the agent quietly stops
        # remembering and the first sign is an answer with no history in it.
        log.error(
            "MEMORY LOSS: all %d items from %s failed to retain. The agent did "
            "not remember this document.",
            submitted,
            request.filename,
        )
    elif submitted and len(memory_ids) < submitted:
        log.warning(
            "Retained only %d of %d items from %s",
            len(memory_ids),
            submitted,
            request.filename,
        )
    else:
        log.info(
            "Retained %d memories from %s (%d items submitted)",
            len(memory_ids),
            request.filename,
            submitted,
        )
    return RetainResponse(memoriesWritten=len(memory_ids), memoryIds=memory_ids)
