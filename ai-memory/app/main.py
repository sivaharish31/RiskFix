"""RiskFix AI & Memory service.

Serves the Layer 2 API from docs/API-CONTRACT.md on port 8000.
Consumed by the Spring Boot backend only — never exposed to the browser, because
the Gemini and Hindsight keys live here.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .answering import answer_question
from .config import settings
from .extraction import extract_from_text
from .gemini import GeminiError, gemini_reachable
from .ingestion import retain_document
from .memory import (
    MemoryUnavailableError,
    close_client,
    hindsight_reachable,
    list_recent,
    search_memories,
)
from .mental_model import (
    get_model,
    load_snapshots,
    refresh_model,
    snapshot_now,
)
from .patterns import detect_recurring_findings
from .readiness import build_readiness
from .risk import DEFAULT_STALE_AFTER_MONTHS, assess_remediation_risk
from .models import (
    AnswerRequest,
    AnswerResponse,
    ErrorResponse,
    MentalModel,
    MentalModelRefresh,
    MentalModelSnapshot,
    ReadinessResponse,
    RemediationRiskResponse,
    ExtractRequest,
    ExtractResponse,
    HealthResponse,
    MemoryItem,
    RecurringResponse,
    RetainRequest,
    RetainResponse,
)
from .stubs import stub_memories

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-7s %(name)s | %(message)s",
)
log = logging.getLogger("riskfix.ai")

@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    log.info(
        "RiskFix AI & Memory starting | bank=%s | stubs=%s",
        settings.hindsight_bank_id,
        settings.safe_summary()["stubs"],
    )
    yield
    close_client()


app = FastAPI(
    lifespan=lifespan,
    title="RiskFix AI & Memory Service",
    version="0.1.0",
    description=(
        "Gemini extraction and Hindsight persistent memory for the RiskFix "
        "compliance agent. Internal service — not public."
    ),
)

# Off unless ALLOWED_ORIGINS is set. The normal path is backend -> this service,
# server-to-server, where CORS plays no part; this exists only for a deployment
# where the browser must call this service directly. Exact origins, never "*",
# because the Gemini and Hindsight keys live in this process.
if settings.allowed_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type"],
    )
    log.info("CORS enabled for: %s", ", ".join(settings.allowed_origins))


# --------------------------------------------------------------------------
# Errors — every failure returns the contract's {error, message, retryable}
# --------------------------------------------------------------------------
@app.exception_handler(GeminiError)
async def gemini_error_handler(_: Request, exc: GeminiError) -> JSONResponse:
    log.warning("GeminiError: %s", exc)
    return JSONResponse(
        status_code=502 if exc.retryable else 400,
        content=ErrorResponse(
            error="EXTRACTION_FAILED",
            message=str(exc),
            retryable=exc.retryable,
        ).model_dump(),
    )


@app.exception_handler(MemoryUnavailableError)
async def memory_unavailable_handler(_: Request, exc: MemoryUnavailableError) -> JSONResponse:
    log.error("MemoryUnavailableError: %s", exc)
    return JSONResponse(
        status_code=503,
        content=ErrorResponse(
            error="MEMORY_UNAVAILABLE",
            message="The memory store could not be reached, so this cannot be assessed. "
            "This is not the same as nothing being at risk.",
            retryable=True,
        ).model_dump(),
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(
    _: Request, exc: RequestValidationError
) -> JSONResponse:
    """FastAPI returns {detail: [...]} by default; the contract says every
    non-2xx uses {error, message, retryable}. Member 2 parses that shape."""
    problems = "; ".join(
        f"{'.'.join(str(part) for part in err.get('loc', ()))}: {err.get('msg', '')}"
        for err in exc.errors()
    )
    return JSONResponse(
        status_code=422,
        content=ErrorResponse(
            error="INVALID_REQUEST",
            message=problems or "Request body failed validation",
            retryable=False,
        ).model_dump(),
    )


@app.exception_handler(Exception)
async def unhandled_error_handler(_: Request, exc: Exception) -> JSONResponse:
    log.exception("Unhandled error")
    return JSONResponse(
        status_code=500,
        content=ErrorResponse(
            error="INTERNAL_ERROR",
            message=str(exc) or "Unexpected error in the AI & Memory service",
            retryable=True,
        ).model_dump(),
    )


# --------------------------------------------------------------------------
# Health
# --------------------------------------------------------------------------
@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Liveness and dependency check. Reports no secrets."""
    # Report real dependency state. Do NOT let stub mode mask an unreachable
    # dependency — the backend proxies this to the dashboard, and a green light
    # that means "stubbed" instead of "working" is worse than a red one.
    gemini_ok = gemini_reachable()
    hindsight_ok = hindsight_reachable()
    stubbed = settings.stub_extraction or settings.stub_memory or settings.stub_answer
    if gemini_ok and hindsight_ok:
        status = "stubbed" if stubbed else "ok"
    else:
        status = "stubbed" if stubbed else "degraded"
    return HealthResponse(
        status=status,
        geminiReachable=gemini_ok,
        hindsightReachable=hindsight_ok,
        bankId=settings.hindsight_bank_id,
        config=settings.safe_summary(),
    )


# --------------------------------------------------------------------------
# Extraction
# --------------------------------------------------------------------------
@app.post("/extract", response_model=ExtractResponse)
def extract(request: ExtractRequest) -> ExtractResponse:
    """Extract structured compliance data from extracted document text."""
    log.info("POST /extract documentId=%s file=%s chars=%d",
             request.documentId, request.filename, len(request.text))
    return extract_from_text(request)


# --------------------------------------------------------------------------
# Memory ingestion
# --------------------------------------------------------------------------
@app.post("/retain", response_model=RetainResponse)
def retain(request: RetainRequest) -> RetainResponse:
    """Write a document's extracted compliance data into Hindsight.

    Afterwards, record a timeline snapshot and ask Hindsight to rebuild the
    narrative. Both happen ON THIS REQUEST and both are fast: the rebuild is
    queued server-side and returns at once, and the snapshot reads what is
    currently stored rather than waiting for the new version.

    This used to run in a FastAPI background task, which broke everything -- see
    snapshot_now() in mental_model.py. Never move Hindsight calls off the request
    path without making the whole service async.
    """
    log.info("POST /retain documentId=%s file=%s", request.documentId, request.filename)
    response = retain_document(request)
    if not settings.stub_memory:
        snapshot_now(request.filename)
    return response


# --------------------------------------------------------------------------
# Answering
# --------------------------------------------------------------------------
@app.post("/answer", response_model=AnswerResponse)
def answer(request: AnswerRequest) -> AnswerResponse:
    """Answer a question using recalled memory plus current verified records."""
    log.info("POST /answer question=%r", request.question[:120])
    return answer_question(request)


# --------------------------------------------------------------------------
# Memory Center
# --------------------------------------------------------------------------
@app.get("/memory/recent", response_model=list[MemoryItem])
def memory_recent(limit: int = Query(default=20, ge=1, le=100)) -> list[MemoryItem]:
    """Recent memories, for the Memory Center screen."""
    if settings.stub_memory:
        return stub_memories()[:limit]
    return list_recent(limit=limit)


@app.get("/memory/search", response_model=list[MemoryItem])
def memory_search(
    q: str = Query(min_length=1, description="Search query"),
    limit: int = Query(default=20, ge=1, le=100),
) -> list[MemoryItem]:
    """Search the agent's memory. Returns [] when nothing matches — never padded."""
    if settings.stub_memory:
        needle = q.lower()
        return [m for m in stub_memories() if needle in m.text.lower()][:limit]
    return search_memories(q, limit=limit)


# --------------------------------------------------------------------------
# Patterns
# --------------------------------------------------------------------------
@app.get("/patterns/recurring", response_model=RecurringResponse)
def patterns_recurring(
    min_years: int = Query(default=2, ge=2, le=20, description="Minimum distinct audit years"),
) -> RecurringResponse:
    """Controls with findings in two or more distinct audit years.

    Detection is deterministic from memory tags, not inferred by the model, so a
    pattern is never hallucinated. Returns an empty list when the bank holds only
    one audit year — that is a correct answer, not a failure.
    """
    if settings.stub_memory:
        return RecurringResponse(patterns=[], auditYearsCovered=[], controlsWithFindings=0)
    return detect_recurring_findings(min_years=min_years)


@app.get("/memory/model", response_model=MentalModel | None)
def memory_model() -> MentalModel | None:
    """Hindsight's synthesised narrative of the bank, as it stands now.

    `content` is null while a refresh is still queued, and `isStale` is true once
    memories have arrived since the last rebuild. Both are real states worth
    showing: an agent that admits its understanding is out of date is behaving
    correctly, not failing.

    The content is markdown -- the one place in this API where it is. The plain
    prose rule that applies to /answer does not apply here.
    """
    if settings.stub_memory:
        return None
    return get_model()


@app.post("/memory/model/refresh", response_model=MentalModelRefresh)
def memory_model_refresh() -> MentalModelRefresh:
    """Ask Hindsight to rebuild the narrative.

    Asynchronous: it returns as soon as the job is queued. Poll GET /memory/model
    and expect 10-30 seconds.
    """
    if settings.stub_memory:
        return MentalModelRefresh(status="unavailable", operationId=None)
    return refresh_model()


@app.get("/memory/model/timeline", response_model=list[MentalModelSnapshot])
def memory_model_timeline() -> list[MentalModelSnapshot]:
    """How the agent's understanding changed, oldest first.

    One snapshot per document ingested, taken after Hindsight rebuilt the
    narrative. These are ours, not Hindsight's: get_mental_model_history returns
    [] on our plan, so a timeline built on it would always be empty.
    """
    return load_snapshots()


@app.get("/readiness", response_model=ReadinessResponse)
def readiness(
    target_year: int = Query(
        default=2027, ge=2000, le=2100, description="The audit cycle being prepared for"
    ),
) -> ReadinessResponse:
    """Which controls are most at risk going into the target audit, and why.

    Built with Hindsight `reflect`, which synthesises across the whole bank rather
    than retrieving from it, under a response schema. Every claim is traceable:
    `basedOn` is reflect's own provenance.

    `predictedRecurrence` is derived from recurrence and evidence state rather
    than asked of the model - a prediction a model was simply told to make is not
    something a compliance tool should publish.

    Cached, because one call costs roughly 79k tokens and ten seconds. An empty
    `summary` with no controls means the bank could not be reached.
    """
    if settings.stub_memory:
        return ReadinessResponse(targetYear=target_year, summary="", controls=[], basedOn=[])
    return build_readiness(target_year)


@app.get("/risk/remediation", response_model=RemediationRiskResponse)
def risk_remediation(
    stale_after_months: int = Query(
        default=DEFAULT_STALE_AFTER_MONTHS,
        ge=1,
        le=120,
        description="Months after which verified evidence is treated as stale",
    ),
) -> RemediationRiskResponse:
    """Findings whose remediation the current evidence does not support.

    A remediation that was recorded but never independently verified is the gap
    this exists to surface, and it is only visible across audit cycles.

    Scope and score are both deterministic: a finding is in scope only where a
    remediation cycle demonstrably happened, and riskLevel comes from a fixed
    table, never from the model. An empty `atRisk` therefore means every recorded
    remediation is backed by current verified evidence - a real answer, not a
    failure.
    """
    if settings.stub_memory:
        return RemediationRiskResponse(staleAfterMonths=stale_after_months, atRisk=[])
    return assess_remediation_risk(stale_after_months=stale_after_months)


@app.get("/")
def root() -> dict[str, object]:
    return {
        "service": "RiskFix AI & Memory",
        "docs": "/docs",
        "contract": "docs/API-CONTRACT.md",
        "stubs": settings.safe_summary()["stubs"],
    }
