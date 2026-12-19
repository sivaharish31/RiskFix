"""Pydantic models mirroring docs/API-CONTRACT.md exactly.

Field names here are the contract. Do not rename anything without group agreement —
Member 1 and Member 2 are coding against these names.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field, field_validator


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
# Partial-date handling
# --------------------------------------------------------------------------
def _coerce_partial_date(value: object) -> object:
    """Accept the partial dates documents actually contain.

    Audit reports say "August 2025" or "2025", and the model returns "2025-08"
    or "2025". Strict datetime parsing rejects both, which silently discarded a
    real evidence record. A partial date is better than no record: widen it to the
    start of the stated month or year.
    """
    if not isinstance(value, str):
        return value
    text = value.strip()
    if len(text) == 7 and text[4] == "-" and text[:4].isdigit():
        return f"{text}-01"
    if len(text) == 4 and text.isdigit():
        return f"{text}-01-01"
    return text


class _PartialDateMixin(BaseModel):
    """Shared validator for the optional date fields on extracted records."""

    @field_validator("lastReviewedAt", "observedAt", mode="before", check_fields=False)
    @classmethod
    def _widen_partial_dates(cls, value: object) -> object:
        return _coerce_partial_date(value)


# --------------------------------------------------------------------------
# Extraction payloads (Gemini output -> backend)
# --------------------------------------------------------------------------
class ExtractedFinding(BaseModel):
    code: str
    # Nullable from the model's perspective: remediation and evidence documents
    # state finding codes and statuses without repeating full audit titles. Rather
    # than dropping an otherwise valid finding, we fall back to the description
    # (which Gemini does populate) or, as a last resort, the finding code itself.
    # We never invent a title: the fallback is always content already in the record.
    title: str | None = None
    description: str | None = None
    # Nullable on purpose: if the document does not state a severity we return
    # null rather than guessing. Never invent a value the source does not contain.
    severity: Severity | None = None
    status: FindingStatus | None = None
    auditYear: int | None = None
    controlCode: str | None = None

    @field_validator("title", mode="before")
    @classmethod
    def _coerce_title(cls, value: object) -> str | None:
        """Reject empty/whitespace-only strings; keep None for downstream fallback."""
        if isinstance(value, str) and not value.strip():
            return None
        return value  # type: ignore[return-value]

    def effective_title(self) -> str:
        """Return the best available title without inventing content.

        Priority: explicit title → first 120 chars of description → finding code.
        Only called when a consumer needs a non-null display string; the stored
        field may still be None so callers that care about data provenance can
        distinguish 'known title' from 'derived title'.
        """
        if self.title:
            return self.title
        if self.description:
            snippet = self.description.strip()
            return snippet[:120] + ("…" if len(snippet) > 120 else "")
        return self.code


class ExtractedControl(_PartialDateMixin):
    code: str
    name: str
    status: ControlStatus | None = None
    lastReviewedAt: datetime | None = None
    evidenceStatus: EvidenceStatus | None = None


class ExtractedEvidence(_PartialDateMixin):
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


class MentalModel(BaseModel):
    """Hindsight's synthesised narrative of the bank, as it stands now."""

    id: str
    name: str
    sourceQuery: str | None = None
    # null while a refresh is still queued. That is a valid state, not an error.
    content: str | None = None
    # The content really does contain ## and **, unlike /answer, which is plain
    # prose. This is the one field in the API that must be rendered as markdown.
    contentFormat: str = "markdown"
    # Hindsight sets this when memories have arrived since the last refresh.
    isStale: bool = False
    lastRefreshedAt: datetime | None = None
    createdAt: datetime | None = None


class MentalModelRefresh(BaseModel):
    status: str
    operationId: str | None = None


class MentalModelSnapshot(BaseModel):
    """The narrative as it stood after one document was ingested."""

    snapshotId: str
    capturedAt: datetime
    afterDocument: str | None = None
    content: str
    contentFormat: str = "markdown"


class RiskLevel(str, Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class RemediationRisk(BaseModel):
    """One finding whose remediation the evidence does not support."""

    findingCode: str
    controlCode: str
    # The AI service does not know control names; the backend fills this in from
    # the Control table, exactly as it already does for RecurringFinding.
    controlName: str | None = None
    claimedStatus: str | None = None
    evidenceStatus: EvidenceStatus | None = None
    # null means nothing was ever verified, which is worse than stale, not better.
    lastVerifiedAt: datetime | None = None
    monthsSinceVerified: int | None = None
    riskLevel: RiskLevel
    reason: str
    # The finding code this control later reappeared as, when it did.
    recurredAs: str | None = None


class ReadinessControl(BaseModel):
    controlCode: str
    # Filled in by the backend from the Control table, as elsewhere.
    controlName: str | None = None
    riskLevel: RiskLevel
    rationale: str
    evidenceGap: str
    # Derived from recurrence and evidence state, never asked of the model.
    predictedRecurrence: bool = False


class ReadinessResponse(BaseModel):
    targetYear: int
    summary: str
    controls: list[ReadinessControl] = []
    # Hindsight's own `based_on` provenance, so every claim is traceable.
    basedOn: list[MemoryItem] = []
    generatedAt: datetime = Field(default_factory=lambda: datetime.now(tz=timezone.utc))


class RemediationRiskResponse(BaseModel):
    generatedAt: datetime = Field(default_factory=lambda: datetime.now(tz=timezone.utc))
    staleAfterMonths: int
    atRisk: list[RemediationRisk] = []


class AnswerRequest(BaseModel):
    question: str = Field(min_length=1)
    records: CurrentRecords = CurrentRecords()
    # False skips recall entirely and answers from `records` alone. This drives
    # the UI's with/without-memory comparison, so it must stay a real answer:
    # see answering.NO_MEMORY_PROMPT.
    useMemory: bool = True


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
# Recurring-finding detection
# --------------------------------------------------------------------------
class RecurringFinding(BaseModel):
    """A control with findings in two or more distinct audit years."""

    controlCode: str
    controlName: str | None = None  # backend fills this from MySQL
    auditYears: list[int] = []
    findingCodes: list[str] = []
    occurrences: int = 0
    severityTrend: str | None = None  # e.g. "HIGH -> CRITICAL"
    latestEvidenceStatus: EvidenceStatus | None = None
    summary: str
    supportingMemories: list["MemoryItem"] = []


class RecurringResponse(BaseModel):
    patterns: list[RecurringFinding] = []
    auditYearsCovered: list[int] = []
    controlsWithFindings: int = 0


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
