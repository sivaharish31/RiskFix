"""Context-aware answering — recall memories, then reason over them.

The prompt keeps three things strictly separated, because conflating them is the
single biggest failure mode of an audit agent:

  1. REMEMBERED HISTORY   - what Hindsight recalled from previous audits
  2. CURRENT VERIFIED STATE - what the database says is true right now
  3. THE QUESTION

A historical finding is not the same as a recorded remediation, and a recorded
remediation is not the same as independently verified current evidence.

There is a second prompt for `useMemory=False`, which drops block 1 entirely. It
exists so the UI can show the same question answered with and without memory, and
it is deliberately NOT a weakened prompt -- see NO_MEMORY_PROMPT.
"""

from __future__ import annotations

import logging
import time

from .config import settings
from .gemini import GeminiError, generate_text
from .memory import recall_memories
from .models import (
    AnswerRequest,
    AnswerResponse,
    CurrentRecords,
    MemoryItem,
    SourceRecord,
)
from .stubs import stub_answer

log = logging.getLogger(__name__)

ANSWER_PROMPT = """\
You are RiskFix, a compliance and audit agent for {org}.

Answer the user's question using the two context blocks below.

Rules you must follow:
- Distinguish clearly between (a) a historical finding, (b) a remediation that was
  recorded as done, and (c) evidence that has been independently verified as current.
- If a remediation is recorded but its evidence is not verified, say so explicitly.
- Cite finding codes and control codes when you use them.
- Only use facts present in the context blocks. Do not invent findings, controls,
  dates, evidence or citations.
- If the context does not answer the question, say what is missing rather than guessing.
- Be concise: a short paragraph, not a report.
- Write plain prose. No markdown, no asterisks, no bullet points, no headings —
  the answer is rendered as plain text, so ** and * would show up literally.

--- REMEMBERED HISTORY (recalled from previous audits) ---
{memories}
--- END REMEMBERED HISTORY ---

--- CURRENT VERIFIED STATE (from the compliance database) ---
{records}
--- END CURRENT VERIFIED STATE ---

QUESTION: {question}
"""

NO_MEMORY_NOTE = (
    "(No prior audit memories were recalled for this question. Answer only from the "
    "current verified state, and say plainly that no audit history is available.)"
)

# Used when the caller asks for an answer WITHOUT memory, to drive the UI's
# side-by-side comparison.
#
# This prompt is deliberately not crippled. It is the same agent, held to the same
# standards of accuracy and citation, with only one thing taken away: the audit
# history. Telling it to be vague, or to apologise for having no memory, would make
# the comparison a strawman -- and the comparison is the thing we are asking judges
# to believe. A competent database-only answer that happens to miss the recurrence,
# the origin year and the claimed-versus-verified distinction is a far stronger
# argument than a deliberately bad one.
NO_MEMORY_PROMPT = """\
You are RiskFix, a compliance and audit agent for {org}.

You have no access to historical audit records. Answer the question using the
current state block below, and nothing else.

Rules you must follow:
- Answer the question directly and confidently from the current state.
- Cite finding codes and control codes when you use them.
- Only use facts present in the context block. Do not invent findings, controls,
  dates, evidence or citations.
- Do not speculate about previous audits, earlier findings, or how anything came to
  be in its current state. You do not have that information.
- If the current state does not answer the question, say what is missing.
- Be concise: a short paragraph, not a report.
- Write plain prose. No markdown, no asterisks, no bullet points, no headings --
  the answer is rendered as plain text, so ** and * would show up literally.

--- CURRENT VERIFIED STATE (from the compliance database) ---
{records}
--- END CURRENT VERIFIED STATE ---

QUESTION: {question}
"""


def _format_memories(memories: list[MemoryItem]) -> str:
    if not memories:
        return NO_MEMORY_NOTE
    lines = []
    for item in memories:
        tags = ", ".join(item.tags) if item.tags else "untagged"
        source = item.sourceDocument or "unknown source"
        lines.append(f"- [{item.type.value}] {item.text} (source: {source}; tags: {tags})")
    return "\n".join(lines)


def _format_records(records: CurrentRecords) -> str:
    if not records.findings and not records.controls:
        return "(No current records were supplied.)"
    lines = []
    for finding in records.findings:
        bits = [f"- FINDING {finding.code}: {finding.effective_title()}"]
        if finding.status:
            bits.append(f"status={finding.status.value}")
        if finding.severity:
            bits.append(f"severity={finding.severity.value}")
        if finding.auditYear:
            bits.append(f"auditYear={finding.auditYear}")
        if finding.controlCode:
            bits.append(f"control={finding.controlCode}")
        lines.append(" | ".join(bits))
    for control in records.controls:
        bits = [f"- CONTROL {control.code}: {control.name}"]
        if control.status:
            bits.append(f"status={control.status.value}")
        if control.evidenceStatus:
            bits.append(f"evidence={control.evidenceStatus.value}")
        lines.append(" | ".join(bits))
    return "\n".join(lines)


def _source_records(
    memories: list[MemoryItem], records: CurrentRecords
) -> list[SourceRecord]:
    """Build the clickable source chips the frontend renders under an answer.

    Only includes codes that actually appear in the recalled memories, so a chip
    always traces back to something real.
    """
    cited_findings = {
        tag.split(":", 1)[1]
        for item in memories
        for tag in item.tags
        if tag.startswith("finding:")
    }
    cited_controls = {
        tag.split(":", 1)[1]
        for item in memories
        for tag in item.tags
        if tag.startswith("control:")
    }

    sources: list[SourceRecord] = []
    for finding in records.findings:
        if finding.code in cited_findings:
            sources.append(
                SourceRecord(type="FINDING", id=finding.code, label=finding.effective_title())
            )
    for control in records.controls:
        if control.code in cited_controls:
            sources.append(
                SourceRecord(type="CONTROL", id=control.code, label=control.name)
            )
    return sources


def answer_question(request: AnswerRequest) -> AnswerResponse:
    """Synthesise a source-backed answer, with or without recalled memory.

    `request.useMemory=False` skips recall entirely and answers from the supplied
    records alone. It is a real Gemini call, not a stub and not a degraded path:
    the whole value of the with/without comparison is that the only variable is
    memory, so faking the weaker half would be fabricating the result.
    """
    if settings.stub_answer:
        log.info("STUB_ANSWER is on; returning a stub answer")
        return stub_answer(request.question)

    started = time.perf_counter()

    if request.useMemory:
        # Scope the recall to our demo tag so unrelated banks cannot bleed in.
        memories = recall_memories(
            query=request.question,
            tags=[settings.demo_tag],
            tags_match="any",
            budget="mid",
        )
    else:
        # Not an empty recall -- no recall at all. Nothing is sent to Hindsight,
        # which is what makes this an honest "before" rather than a filtered view.
        memories = []
        log.info("useMemory=false; skipping recall for: %.60s", request.question)

    # The model sees the broad set (answer quality depends on it); the UI gets a
    # trimmed, deduped list, because 70+ near-identical entries under an answer
    # reads as noise rather than as precision.
    prompt_memories = memories[: settings.memory_prompt_limit]
    display_memories = memories[: settings.memory_display_limit]

    if request.useMemory:
        prompt = ANSWER_PROMPT.format(
            org="Nexora Technologies",
            memories=_format_memories(prompt_memories),
            records=_format_records(request.records),
            question=request.question,
        )
    else:
        prompt = NO_MEMORY_PROMPT.format(
            org="Nexora Technologies",
            records=_format_records(request.records),
            question=request.question,
        )

    try:
        answer = generate_text(prompt)
    except GeminiError:
        log.exception("Answer synthesis failed")
        raise

    elapsed_ms = int((time.perf_counter() - started) * 1000)
    log.info(
        "Answered in %dms | useMemory=%s recalled=%d prompt=%d shown=%d",
        elapsed_ms,
        request.useMemory,
        len(memories),
        len(prompt_memories),
        len(display_memories),
    )

    return AnswerResponse(
        answer=answer,
        # Honest: empty recall means usedMemory is false. Never pad this.
        usedMemory=bool(memories),
        memoriesUsed=display_memories,
        # Chips come from the full recalled set, so a cited code is not dropped
        # just because its memory fell below the display cut. With useMemory=false
        # this is empty, and correctly so: without memory there is no traceable
        # provenance chain to show, which is precisely the point being made.
        records=_source_records(memories, request.records),
        latencyMs=elapsed_ms,
    )
