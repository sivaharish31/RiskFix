"""Pydantic models mirroring docs/API-CONTRACT.md exactly.

Field names here are the contract. Do not rename anything without group agreement —
Member 1 and Member 2 are coding against these names.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field


# --------------------------------------------------------------------------
# Enums (string values match the contract, uppercase)
# --------------------------------------------------------------------------
class Severity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class FindingStatus(str, Enum):
    OPEN = "OPEN"
    IN_PROGRESS = "IN_PROGRESS"
    REMEDIATED = "REMEDIATED"
    VERIFIED = "VERIFIED"


class ControlStatus(str, Enum):
    ACTIVE = "ACTIVE"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    FAILING = "FAILING"


class EvidenceStatus(str, Enum):
    MISSING = "MISSING"
    PENDING_VERIFICATION = "PENDING_VERIFICATION"
    VERIFIED = "VERIFIED"
    OUTDATED = "OUTDATED"


class MemoryType(str, Enum):
    """Hindsight memory types. Verified against the Hindsight docs."""

    WORLD = "world"
    EXPERIENCE = "experience"
    OBSERVATION = "observation"


# --------------------------------------------------------------------------
# Extraction payloads (Gemini output -> backend)
# --------------------------------------------------------------------------
class ExtractedFinding(BaseModel):
    code: str
    title: str
    description: str | None = None
    # Nullable on purpose: if the document does not state a severity we return
    # null rather than guessing. Never invent a value the source does not contain.
    severity: Severity | None = None
    status: FindingStatus | None = None
    auditYear: int | None = None
    controlCode: str | None = None


class ExtractedControl(BaseModel):
    code: str
    name: str
    status: ControlStatus | None = None
    lastReviewedAt: datetime | None = None
    evidenceStatus: EvidenceStatus | None = None


class ExtractedEvidence(BaseModel):
    controlCode: str | None = None
    findingCode: str | None = None
    description: str
    evidenceStatus: EvidenceStatus | None = None
    observedAt: datetime | None = None


class ExtractRequest(BaseModel):
    documentId: int
    filename: str
    text: str = Field(min_length=1)


class ExtractResponse(BaseModel):
    findings: list[ExtractedFinding] = []
    controls: list[ExtractedControl] = []
    evidence: list[ExtractedEvidence] = []


# --------------------------------------------------------------------------
# Memory payloads
# --------------------------------------------------------------------------
class MemoryItem(BaseModel):
    id: str
    text: str
    type: MemoryType = MemoryType.EXPERIENCE
    createdAt: datetime = Field(
        default_factory=lambda: datetime.now(tz=timezone.utc)
    )
    sourceDocument: str | None = None
    tags: list[str] = []


class RetainRequest(BaseModel):
    documentId: int
    filename: str
    findings: list[ExtractedFinding] = []
    controls: list[ExtractedControl] = []
    evidence: list[ExtractedEvidence] = []


class RetainResponse(BaseModel):
    memoriesWritten: int
    memoryIds: list[str] = []


# --------------------------------------------------------------------------
# Answer payloads
# --------------------------------------------------------------------------
class Finding(ExtractedFinding):
    """A persisted finding as the backend sends it back to us."""

    id: int | None = None
    sourceDocumentId: int | None = None
    demoData: bool = True


class Control(ExtractedControl):
    id: int | None = None
    demoData: bool = True


class CurrentRecords(BaseModel):
    """Current verified state from MySQL, supplied by the backend.

    The agent compares this against what it remembers — that comparison is the product.
    """

    findings: list[Finding] = []
    controls: list[Control] = []


class AnswerRequest(BaseModel):
    question: str = Field(min_length=1)
    records: CurrentRecords = CurrentRecords()


class SourceRecord(BaseModel):
    type: str  # FINDING | CONTROL | DOCUMENT
    id: str
    label: str


class AnswerResponse(BaseModel):
    answer: str
    usedMemory: bool
    memoriesUsed: list[MemoryItem] = []
    records: list[SourceRecord] = []
    latencyMs: int | None = None


# --------------------------------------------------------------------------
# Health + errors
# --------------------------------------------------------------------------
class HealthResponse(BaseModel):
    status: str
    geminiReachable: bool
    hindsightReachable: bool
    bankId: str
    config: dict[str, object] = {}


class ErrorResponse(BaseModel):
    """The shared error shape from docs/API-CONTRACT.md."""

    error: str
    message: str
    retryable: bool = False
