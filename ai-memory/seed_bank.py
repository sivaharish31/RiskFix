"""Build a fresh, fully seeded Hindsight bank for the demo. Reproducible and safe.

    python seed_bank.py --bank nexora-demo-v2

Creates the bank (bootstrap_bank.py's configuration), ingests the three Nexora
documents in audit order through the real extract and retain path, rebuilds the
mental model after each one and records a snapshot of it, then checks that the
results the demo depends on are actually there.

WHY A FRESH BANK AT ALL: a Hindsight bank is cumulative and cannot be rewound or
have memories deleted, so a bank that has been re-seeded carries its duplicates
forever, and a bank that already holds all three audit years cannot show an agent
improving as documents arrive. A new bank id is the only reset there is.

It refuses to touch nexora-demo, and never deletes anything.

FILENAMES MATTER. Memories are keyed on the filename (see ingestion.document_ref),
so seeding as nexora-audit-2024.pdf and later uploading nexora-audit-2024.pdf
through the backend replaces these memories instead of duplicating them. Seed with
the names the demo will actually upload (--ext), or the first upload adds a second
set.

Costs a few Gemini calls and about three minutes. Needs HINDSIGHT_API_KEY and
GEMINI_API_KEY in the root .env.
"""

from __future__ import annotations

import argparse
import os
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).parent
DEMO_DIR = HERE / "demo-data"
STEMS = ["nexora-audit-2024", "nexora-remediation-2025", "nexora-audit-2026"]
GOLDEN = "Did we have any previous problems with access control, and are they resolved?"


def parse() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--bank", required=True, help="new bank id, e.g. nexora-demo-v2")
    ap.add_argument("--ext", default="pdf", choices=["pdf", "docx", "txt"],
                    help="extension to record in the filename (default pdf)")
    return ap.parse_args()


def main() -> int:
    args = parse()
    if args.bank == "nexora-demo":
        print("Refusing: nexora-demo is the existing bank. Pick a new id.")
        return 2

    # Settings read the environment at import, so set the bank before importing app.
    os.environ["HINDSIGHT_BANK_ID"] = args.bank
    sys.path.insert(0, str(HERE))
    from dotenv import load_dotenv

    load_dotenv(HERE.parent / ".env")
    os.environ["HINDSIGHT_BANK_ID"] = args.bank
    os.environ.setdefault(
        "SNAPSHOT_PATH", str(HERE / "data" / f"mental-model-snapshots-{args.bank}.json")
    )

    from app.answering import answer_question
    from app.config import settings
    from app.extraction import extract_from_text
    from app.ingestion import retain_document
    from app.memory import close_client, get_client
    from app.mental_model import ensure_model, get_model, refresh_model, save_snapshot
    from app.models import AnswerRequest, CurrentRecords, ExtractRequest, RetainRequest
    from app.patterns import detect_recurring_findings
    from app.risk import assess_remediation_risk

    assert settings.hindsight_bank_id == args.bank
    if any(settings.safe_summary()["stubs"].values()):  # type: ignore[union-attr]
        print("A STUB_* flag is on; this would not build a real bank. Aborting.")
        return 1

    import bootstrap_bank

    print(f"Bank      : {args.bank}")
    print(f"Snapshots : {settings.snapshot_path}")
    if bootstrap_bank.main() != 0:
        return 1
    client = get_client()

    def memory_count() -> int:
        try:
            return len(client.list_memories(bank_id=args.bank, limit=1000).items or [])
        except Exception:  # noqa: BLE001
            return -1

    def settle(limit_s: int = 90) -> int:
        """Retain is processed server-side; wait until the count stops moving."""
        last, stable = -2, 0
        for _ in range(limit_s):
            n = memory_count()
            stable = stable + 1 if n == last else 0
            last = n
            if stable >= 6:
                break
            time.sleep(1)
        return last

    def rebuild_and_snapshot(after: str, wait_s: int = 150) -> None:
        """Rebuild the narrative, wait for it, and record exactly what it says."""
        before = get_model()
        was = before.lastRefreshedAt if before else None
        refresh_model()
        deadline = time.monotonic() + wait_s
        while time.monotonic() < deadline:
            time.sleep(4)
            now = get_model()
            if now and now.content and now.lastRefreshedAt != was:
                save_snapshot(now.content, after)
                print(f"    snapshot recorded ({len(now.content)} chars)")
                return
        print("    WARNING: narrative did not refresh in time; no snapshot for this step")

    ensure_model()
    for stem in STEMS:
        source = DEMO_DIR / f"{stem}.txt"
        filename = f"{stem}.{args.ext}"
        print(f"\n== {filename}")
        started = time.perf_counter()
        extracted = extract_from_text(
            ExtractRequest(documentId=0, filename=filename, text=source.read_text(encoding="utf-8"))
        )
        if not extracted.findings:
            print("    FAIL: extraction returned no findings; stopping so the bank is not half-built")
            return 1
        retained = retain_document(
            RetainRequest(
                documentId=0,
                filename=filename,
                findings=extracted.findings,
                controls=extracted.controls,
                evidence=extracted.evidence,
            )
        )
        total = settle()
        print(f"    {len(extracted.findings)} findings, {retained.memoriesWritten} written, "
              f"{total} in the bank, {time.perf_counter() - started:.0f}s")
        rebuild_and_snapshot(filename)

    print("\n== Checks")
    failures: list[str] = []
    patterns = {p.controlCode: p for p in detect_recurring_findings(2).patterns}
    if set(patterns) != {"AC-01", "BR-04", "DR-02"}:
        failures.append(f"recurring controls are {sorted(patterns)}, expected AC-01, BR-04, DR-02")
    at_risk = {r.findingCode for r in assess_remediation_risk().atRisk}
    if not {"FIND-001", "FIND-002", "FIND-003"} <= at_risk:
        failures.append(f"at-risk findings are {sorted(at_risk)}")
    answer = answer_question(AnswerRequest(question=GOLDEN, records=CurrentRecords()))
    if not answer.usedMemory or "FIND-001" not in answer.answer:
        failures.append("golden question did not recall FIND-001")
    model = get_model()
    print(f"  memories        : {memory_count()}")
    print(f"  recurring       : {sorted(patterns)}")
    print(f"  at risk         : {sorted(at_risk)}")
    print(f"  golden answer   : {len(answer.memoriesUsed)} memories used")
    print(f"  mental model    : {'built' if model and model.content else 'MISSING'}")
    close_client()
    if failures:
        print("\nFAIL")
        for f in failures:
            print("  -", f)
        return 1

    print(f"""
PASS. To switch the demo to this bank:
  1. set HINDSIGHT_BANK_ID={args.bank} in the root .env
  2. restart the AI service (it reads the bank at start)
  3. stop the backend, delete backend/data/riskfix.mv.db, start it again
  4. upload the three documents through the backend using the SAME filenames
     (*.{args.ext}) in order: 2024 audit, 2025 remediation, 2026 audit. Their
     memories replace the ones seeded here, so the bank does not grow.
To go back, set HINDSIGHT_BANK_ID=nexora-demo again and restart the AI service.""")
    return 0


if __name__ == "__main__":
    sys.exit(main())
