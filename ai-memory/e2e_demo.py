"""End-to-end check of the whole memory loop, with no stubs.

Runs the actual demo story: ingest the 2024 audit, ingest the 2025 remediation
report, then ask the golden question and show which memories the answer used.

    python e2e_demo.py

Requires a Hindsight Cloud API key, a Gemini key, and the bank created by
bootstrap_bank.py. Spends a small amount of credit.
"""

from __future__ import annotations

import pathlib
import sys
import time

from app.answering import answer_question
from app.config import settings
from app.extraction import extract_from_text
from app.ingestion import retain_document
from app.memory import close_client, list_recent
from app.models import AnswerRequest, CurrentRecords, ExtractRequest, RetainRequest

DEMO_DIR = pathlib.Path(__file__).parent / "demo-data"
DOCS = [
    (1, "nexora-audit-2024.txt"),
    (2, "nexora-remediation-2025.txt"),
]
GOLDEN_QUESTION = (
    "Did we have any previous problems with access control, and are they resolved?"
)
FOLLOW_UP = "Which controls still have evidence that has not been verified?"


def rule(title: str) -> None:
    print()
    print("=" * 78)
    print(title)
    print("=" * 78)


def main() -> int:
    rule("RiskFix end-to-end - no stubs")
    print(f"  bank    : {settings.hindsight_bank_id}")
    print(f"  model   : {settings.gemini_model}")
    print(f"  stubs   : {settings.safe_summary()['stubs']}")
    if any(settings.safe_summary()["stubs"].values()):  # type: ignore[union-attr]
        print()
        print("  WARNING: a stub flag is still on; this is not a real end-to-end run.")

    total_memories = 0
    for document_id, filename in DOCS:
        path = DEMO_DIR / filename
        if not path.exists():
            print(f"FAIL: missing demo file {path}")
            return 1
        text = path.read_text(encoding="utf-8")

        rule(f"INGEST  {filename}  ({len(text)} chars)")

        started = time.perf_counter()
        extracted = extract_from_text(
            ExtractRequest(documentId=document_id, filename=filename, text=text)
        )
        print(f"  extract: {time.perf_counter() - started:.1f}s")
        print(f"    findings ({len(extracted.findings)}):")
        for f in extracted.findings:
            print(
                f"      {f.code:9} {str(f.severity and f.severity.value):8} "
                f"{str(f.status and f.status.value):13} {f.controlCode or '-':7} {f.title[:46]}"
            )
        print(f"    controls ({len(extracted.controls)}):")
        for c in extracted.controls:
            print(
                f"      {c.code:9} {str(c.evidenceStatus and c.evidenceStatus.value):22} {c.name[:40]}"
            )
        print(f"    evidence ({len(extracted.evidence)})")

        started = time.perf_counter()
        retained = retain_document(
            RetainRequest(
                documentId=document_id,
                filename=filename,
                findings=extracted.findings,
                controls=extracted.controls,
                evidence=extracted.evidence,
            )
        )
        print(f"  retain : {time.perf_counter() - started:.1f}s -> "
              f"{retained.memoriesWritten} memories written")
        total_memories += retained.memoriesWritten

    rule("MEMORY CENTER  (list_recent)")
    recent = list_recent(limit=30)
    print(f"  {len(recent)} memories in the bank")
    for item in recent[:12]:
        print(f"    [{item.type.value:11}] {item.text[:88]}")
    if len(recent) > 12:
        print(f"    ... and {len(recent) - 12} more")

    for question in (GOLDEN_QUESTION, FOLLOW_UP):
        rule(f"ASK  {question}")
        response = answer_question(
            AnswerRequest(question=question, records=CurrentRecords())
        )
        print(f"  usedMemory   : {response.usedMemory}")
        print(f"  memoriesUsed : {len(response.memoriesUsed)}")
        print(f"  latency      : {response.latencyMs}ms")
        print()
        print("  ANSWER:")
        for line in response.answer.splitlines():
            print(f"    {line}")
        print()
        print("  MEMORIES THE ANSWER USED:")
        for item in response.memoriesUsed:
            print(f"    - [{item.type.value}] {item.text[:94]}")

    rule("RESULT")
    print(f"  memories written this run : {total_memories}")
    print(f"  memories in bank          : {len(recent)}")
    print("  PASS" if total_memories and recent else "  FAIL - nothing was retained")
    return 0 if (total_memories and recent) else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    finally:
        close_client()
