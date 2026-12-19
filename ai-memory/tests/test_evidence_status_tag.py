"""The evidence state comes from the `evidence:` tag, with the text scan as a fallback.

Hindsight rewrites retained text into its own facts and can drop the status word, so a
2027 re-test that VERIFIED BR-04 left no "verified" in the text. Found by rehearsing the
2027 upload: the risk and readiness screens stayed on the 2025 PENDING_VERIFICATION.
"""

from __future__ import annotations

from datetime import datetime, timezone

from app.memory import build_tags
from app.models import EvidenceStatus, MemoryItem
from app.patterns import evidence_by_control


def _item(text: str, year: int, *tags: str) -> MemoryItem:
    return MemoryItem(
        id=f"{year}-{len(text)}",
        text=text,
        createdAt=datetime(year, 6, 1, tzinfo=timezone.utc),
        tags=["control:BR-04", "kind:evidence", *tags],
    )


def test_build_tags_carries_the_status():
    assert "evidence:VERIFIED" in build_tags(control_code="BR-04", kind="evidence", evidence_status="VERIFIED")
    assert not any(t.startswith("evidence:") for t in build_tags(control_code="BR-04", kind="evidence"))


def test_tag_wins_when_the_text_dropped_the_word():
    old = _item("The first test is in PENDING_VERIFICATION status.", 2025)
    new = _item("A full restoration was performed for BR-04.", 2027, "evidence:VERIFIED")
    assert evidence_by_control([], [old, new]) == {"BR-04": EvidenceStatus.VERIFIED}


def test_without_the_tag_the_untagged_2027_text_cannot_supersede():
    old = _item("The first test is in PENDING_VERIFICATION status.", 2025)
    new = _item("A full restoration was performed for BR-04.", 2027)
    assert evidence_by_control([], [old, new]) == {"BR-04": EvidenceStatus.PENDING_VERIFICATION}


def test_text_fallback_still_works_for_older_banks():
    assert evidence_by_control([], [_item("Evidence is MISSING.", 2026)]) == {"BR-04": EvidenceStatus.MISSING}


def test_worst_case_within_a_year_still_applies_to_tags():
    a = _item("Test passed.", 2027, "evidence:VERIFIED")
    b = _item("Second system has no test.", 2027, "evidence:MISSING")
    assert evidence_by_control([], [a, b]) == {"BR-04": EvidenceStatus.MISSING}
