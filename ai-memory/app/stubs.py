"""Contract-shaped stub responses.

These exist for exactly one reason: Member 2 can build and test the whole Spring Boot
pipeline against a live service on port 8000 before the real Gemini and Hindsight
logic lands. Each stub is switched off independently via STUB_* env flags.

The data mirrors the Nexora Technologies demo set in docs/API-CONTRACT.md.
Everything here is fictional and marked as demo data.
"""

from __future__ import annotations

from datetime import datetime, timezone

from .models import (
    AnswerResponse,
    ControlStatus,
    EvidenceStatus,
    ExtractedControl,
    ExtractedEvidence,
    ExtractedFinding,
    ExtractResponse,
    FindingStatus,
    MemoryItem,
    MemoryType,
    Severity,
    SourceRecord,
)


def stub_extraction() -> ExtractResponse:
    """The three Nexora findings, as if Gemini had just extracted them."""
    return ExtractResponse(
        findings=[
            ExtractedFinding(
                code="FIND-001",
                title="Inconsistent privileged access reviews",
                description=(
                    "Privileged access reviews were not performed consistently "
                    "across Q1-Q3 of the audit period."
                ),
                severity=Severity.HIGH,
                status=FindingStatus.REMEDIATED,
                auditYear=2024,
                controlCode="AC-01",
            ),
            ExtractedFinding(
                code="FIND-002",
                title="Missing backup restoration evidence",
                description=(
                    "No evidence of successful backup restoration testing was "
                    "available for the audit period."
                ),
                severity=Severity.HIGH,
                status=FindingStatus.IN_PROGRESS,
                auditYear=2024,
                controlCode="BR-04",
            ),
            ExtractedFinding(
                code="FIND-003",
                title="Incomplete data retention documentation",
                description=(
                    "Data retention schedules were not fully documented for all "
                    "in-scope systems."
                ),
                severity=Severity.MEDIUM,
                status=FindingStatus.IN_PROGRESS,
                auditYear=2024,
                controlCode="DR-02",
            ),
        ],
        controls=[
            ExtractedControl(
                code="AC-01",
                name="Privileged Access Review",
                status=ControlStatus.ACTIVE,
                evidenceStatus=EvidenceStatus.VERIFIED,
            ),
            ExtractedControl(
                code="BR-04",
                name="Backup Restoration Testing",
                status=ControlStatus.NEEDS_REVIEW,
                evidenceStatus=EvidenceStatus.PENDING_VERIFICATION,
            ),
            ExtractedControl(
                code="DR-02",
                name="Data Retention Documentation",
                status=ControlStatus.NEEDS_REVIEW,
                evidenceStatus=EvidenceStatus.MISSING,
            ),
        ],
        evidence=[
            ExtractedEvidence(
                controlCode="AC-01",
                findingCode="FIND-001",
                description="Quarterly privileged access review records for 2025.",
                evidenceStatus=EvidenceStatus.VERIFIED,
            ),
            ExtractedEvidence(
                controlCode="BR-04",
                findingCode="FIND-002",
                description="Updated backup testing procedure document, untested.",
                evidenceStatus=EvidenceStatus.PENDING_VERIFICATION,
            ),
        ],
    )


def stub_memories() -> list[MemoryItem]:
    """Memory items shaped exactly as recall would return them."""
    now = datetime.now(tz=timezone.utc)
    return [
        MemoryItem(
            id="mem_stub_001",
            text=(
                "In the 2024 Nexora Technologies audit, FIND-001 found that "
                "privileged access reviews were inconsistent across Q1-Q3."
            ),
            type=MemoryType.EXPERIENCE,
            createdAt=now,
            sourceDocument="nexora-audit-2024.pdf",
            tags=["demo:true", "finding:FIND-001", "control:AC-01", "year:2024", "kind:finding"],
        ),
        MemoryItem(
            id="mem_stub_002",
            text=(
                "Nexora introduced quarterly privileged access reviews in 2025 to "
                "remediate FIND-001; the finding was recorded as remediated."
            ),
            type=MemoryType.EXPERIENCE,
            createdAt=now,
            sourceDocument="nexora-remediation-2025.docx",
            tags=["demo:true", "finding:FIND-001", "control:AC-01", "year:2025", "kind:remediation"],
        ),
        MemoryItem(
            id="mem_stub_003",
            text=(
                "FIND-002 backup restoration evidence remains pending verification "
                "despite the backup testing procedure being updated."
            ),
            type=MemoryType.OBSERVATION,
            createdAt=now,
            sourceDocument="nexora-remediation-2025.docx",
            tags=["demo:true", "finding:FIND-002", "control:BR-04", "year:2025", "kind:evidence"],
        ),
    ]


def stub_answer(question: str) -> AnswerResponse:
    """A contract-shaped answer. Clearly labelled so nobody demos it by accident."""
    memories = stub_memories()
    return AnswerResponse(
        answer=(
            "[STUB RESPONSE - not generated by Gemini] Yes. FIND-001 in the 2024 audit "
            "found that privileged access reviews were inconsistent across Q1-Q3. "
            "Quarterly reviews were introduced in 2025 and the finding is recorded as "
            "remediated, with AC-01 evidence currently verified. Note that FIND-002's "
            "backup restoration evidence is still pending verification. "
            f"(Question received: {question!r})"
        ),
        usedMemory=True,
        memoriesUsed=memories,
        records=[
            SourceRecord(
                type="FINDING",
                id="FIND-001",
                label="Inconsistent privileged access reviews",
            ),
            SourceRecord(type="CONTROL", id="AC-01", label="Privileged Access Review"),
        ],
        latencyMs=12,
    )
