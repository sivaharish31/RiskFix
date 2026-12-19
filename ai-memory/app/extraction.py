"""Structured compliance extraction from document text.

Hard rule: never invent a finding code, control code, date, severity or citation
that is not present in the source text. If the document does not state something,
the field comes back null.
"""

from __future__ import annotations

import logging

from pydantic import ValidationError

from .config import settings
from .gemini import GeminiError, generate_json
from .models import (
    ExtractedControl,
    ExtractedEvidence,
    ExtractedFinding,
    ExtractRequest,
    ExtractResponse,
)
from .stubs import stub_extraction

log = logging.getLogger(__name__)

MAX_TEXT_CHARS = 60_000

EXTRACTION_PROMPT = """\
You are a compliance analyst extracting structured data from an audit document.

Extract ONLY what the document actually states. This is critical:
- Never invent a finding code, control code, date, severity or status.
- If the document does not state a field, use null for it.
- Do not summarise or infer beyond the text.
- Use the document's own identifiers (e.g. "FIND-001", "AC-01") exactly as written.

Return JSON with exactly these keys: "findings", "controls", "evidence".

findings[]: code, title, description, severity, status, auditYear, controlCode
  severity must be one of: LOW, MEDIUM, HIGH, CRITICAL, or null
  status must be one of: OPEN, IN_PROGRESS, REMEDIATED, VERIFIED, or null
  auditYear: REQUIRED WHENEVER THE DOCUMENT STATES AN AUDIT PERIOD OR REPORTING
    PERIOD. Read it from the document header (for example "Audit Period: 1 January
    2026 - 30 November 2026" means auditYear 2026) and apply that same year to every
    finding raised by this document. Use the END year if the period spans two years.
    Only use null if the document states no audit or reporting period at all. A
    finding that merely REFERS BACK to an earlier audit keeps this document's year,
    not the earlier one.
controls[]: code, name, status, lastReviewedAt, evidenceStatus
  status must be one of: ACTIVE, NEEDS_REVIEW, FAILING, or null
  evidenceStatus must be one of: MISSING, PENDING_VERIFICATION, VERIFIED, OUTDATED, or null
evidence[]: controlCode, findingCode, description, evidenceStatus, observedAt

If a category has nothing in the document, return an empty array for it.

Document filename: {filename}

--- DOCUMENT TEXT ---
{text}
--- END DOCUMENT TEXT ---
"""


def _coerce_list(payload: object, key: str) -> list[dict]:
    if not isinstance(payload, dict):
        return []
    value = payload.get(key)
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict)]


def extract_from_text(request: ExtractRequest) -> ExtractResponse:
    """Extract findings, controls and evidence from document text."""
    if settings.stub_extraction:
        log.info("STUB_EXTRACTION is on; returning stub data for %s", request.filename)
        return stub_extraction()

    text = request.text.strip()
    if len(text) < 200:
        raise GeminiError(
            "Document text is too short to extract from (under 200 characters). "
            "The file may be empty or a scanned image without OCR.",
            retryable=False,
        )

    prompt = EXTRACTION_PROMPT.format(
        filename=request.filename,
        text=text[:MAX_TEXT_CHARS],
    )
    payload = generate_json(prompt)

    # Validate every item individually. Drop and log anything malformed rather
    # than letting unvalidated model output reach the database.
    findings: list[ExtractedFinding] = []
    controls: list[ExtractedControl] = []
    evidence: list[ExtractedEvidence] = []

    for raw in _coerce_list(payload, "findings"):
        try:
            finding = ExtractedFinding.model_validate(raw)
            if finding.title is None:
                log.info(
                    "Finding %s has no explicit title; effective title: %r "
                    "(common for remediation/evidence documents)",
                    finding.code,
                    finding.effective_title(),
                )
            findings.append(finding)
        except ValidationError as exc:
            log.warning("Dropped malformed finding %r: %s", raw, exc)

    for raw in _coerce_list(payload, "controls"):
        try:
            controls.append(ExtractedControl.model_validate(raw))
        except ValidationError as exc:
            log.warning("Dropped malformed control %r: %s", raw, exc)

    for raw in _coerce_list(payload, "evidence"):
        try:
            evidence.append(ExtractedEvidence.model_validate(raw))
        except ValidationError as exc:
            log.warning("Dropped malformed evidence %r: %s", raw, exc)

    log.info(
        "Extracted %d findings, %d controls, %d evidence items from %s",
        len(findings),
        len(controls),
        len(evidence),
        request.filename,
    )
    return ExtractResponse(findings=findings, controls=controls, evidence=evidence)
