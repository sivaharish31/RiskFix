"""Hindsight spike — prove retain and recall work before building on them.

This is the T+0:20 -> T+1:00 task from docs/TEAM-PLAN.md. Nothing else matters
until this prints a recalled memory.

    python spike_hindsight.py

Needs HINDSIGHT_API_KEY (or a self-hosted server at HINDSIGHT_BASE_URL) in .env.
"""

from __future__ import annotations

import sys

from app.config import settings
from app.memory import (
    HINDSIGHT_SDK_AVAILABLE,
    build_tags,
    close_client,
    recall_memories,
    retain_memory,
)

PROBE_CONTENT = (
    "In the 2024 Nexora Technologies audit, FIND-001 found that privileged access "
    "reviews were inconsistent across Q1-Q3."
)
PROBE_QUERY = "Were there problems with privileged access reviews?"


def main() -> int:
    print("=" * 70)
    print("RiskFix - Hindsight spike")
    print("=" * 70)
    print(f"  SDK installed : {HINDSIGHT_SDK_AVAILABLE}")
    print(f"  Base URL      : {settings.hindsight_base_url}")
    print(f"  Bank          : {settings.hindsight_bank_id}")
    print(f"  API key set   : {bool(settings.hindsight_api_key)}")
    print()

    if not HINDSIGHT_SDK_AVAILABLE:
        print("FAIL: hindsight-client is not installed.")
        print("      pip install hindsight-client")
        return 1

    if not settings.hindsight_configured:
        print("FAIL: no API key, and the base URL is not localhost.")
        print("      Sign up at https://ui.hindsight.ai/signup, redeem MEMHACK1218,")
        print("      create the bank, then put the key in .env as HINDSIGHT_API_KEY.")
        return 1

    print("[1/2] retain ...")
    tags = build_tags(
        finding_code="FIND-001", control_code="AC-01", audit_year=2024, kind="finding"
    )
    memory_id = retain_memory(
        content=PROBE_CONTENT,
        tags=tags,
        metadata={"sourceFilename": "spike.py", "severity": "HIGH"},
        document_id="spike:FIND-001",
        context="Spike test from the RiskFix AI & Memory service",
    )
    if not memory_id:
        print("FAIL: retain did not succeed. See the error line logged above.")
        print()
        print("      Most common cause: the WRONG KIND OF KEY.")
        print("      Hindsight issues two different keys:")
        print("        - an INFERENCE key  -> https://inference.hindsight.ai/v1")
        print("          (embeddings and rerank only; not the memory API)")
        print("        - a CLOUD API key   -> https://api.hindsight.ai")
        print("          (retain / recall / reflect -- this is the one we need)")
        print("      A 403 saying 'scoped to the inference API' means you have the")
        print("      first one. Create a Cloud API key at https://ui.hindsight.ai")
        print("      and put it in .env as HINDSIGHT_API_KEY.")
        return 1
    print(f"      retained id={memory_id}")
    print(f"      tags={tags}")
    print()

    print("[2/2] recall ...")
    print(f'      query: "{PROBE_QUERY}"')
    results = recall_memories(query=PROBE_QUERY, tags=[settings.demo_tag])
    if not results:
        print("FAIL: recall returned nothing.")
        print("      Most likely cause: the recall tag filter does not intersect the")
        print("      memory's tags. Tags are visibility scoping in Hindsight.")
        return 1

    print(f"      recalled {len(results)} memory/memories:")
    for item in results:
        print(f"        - [{item.type.value}] {item.text}")
        print(f"          tags={item.tags}")
    print()
    print("=" * 70)
    print("PASS - retain and recall both work.")
    print("Tell the group now: 'Hindsight confirmed working, port 8000 is up.'")
    print("Member 2 is blocked on exactly this.")
    print("=" * 70)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    finally:
        close_client()
