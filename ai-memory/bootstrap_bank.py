"""Create the RiskFix memory bank. Idempotent — safe to re-run.

A Hindsight bank is "one brain for one user, agent, or project". RiskFix uses one:
`nexora-demo`. Its mission and disposition are configured for audit work, which is a
real part of the product and not decoration:

  * Skepticism 5/5   - a remediation that is *recorded as done* is not the same as
                       evidence that has been *independently verified*. The agent
                       should not collapse the two.
  * Literalism 5/5   - cite what the documents say, do not paraphrase findings into
                       something softer or stronger.
  * Observations on  - evidence checks are observations, distinct from world facts.
  * Temporal on      - audit years matter; recurring findings are a time pattern.

    python bootstrap_bank.py
"""

from __future__ import annotations

import sys

from app.config import settings
from app.memory import HINDSIGHT_SDK_AVAILABLE, close_client, describe_api_error, get_client

MISSION = (
    "You are the institutional audit memory for Nexora Technologies. You retain "
    "audit findings, remediation actions and evidence observations across audit "
    "years, and recall them so that recurring compliance problems become visible. "
    "Always distinguish a historical finding from a remediation that was recorded "
    "as complete, and distinguish both from evidence that has been independently "
    "verified as current. Never present an unverified control as verified."
)

RETAIN_MISSION = (
    "Retain audit findings, their severity and status, remediation actions and their "
    "dates, control definitions, and evidence observations with their verification "
    "state. Preserve finding and control identifiers exactly as written."
)

REFLECT_MISSION = (
    "Reason about compliance posture over time: whether a finding recurs across audit "
    "years, whether a remediation has verified evidence behind it, and which controls "
    "carry unresolved or outdated evidence."
)

OBSERVATIONS_MISSION = (
    "Track the verification state of evidence for each control: whether evidence is "
    "missing, pending verification, verified, or outdated."
)


def main() -> int:
    print("=" * 70)
    print("RiskFix - bank bootstrap")
    print("=" * 70)
    print(f"  Base URL : {settings.hindsight_base_url}")
    print(f"  Bank     : {settings.hindsight_bank_id}")
    print()

    if not HINDSIGHT_SDK_AVAILABLE:
        print("FAIL: pip install hindsight-client")
        return 1
    client = get_client()
    if client is None:
        print("FAIL: could not construct the Hindsight client. Is HINDSIGHT_API_KEY set?")
        return 1

    # Already there? Leave it alone.
    try:
        existing = client.banks.list()
    except Exception:  # noqa: BLE001
        existing = None
    if existing is not None:
        banks = getattr(existing, "banks", None) or []
        ids = {getattr(b, "bank_id", None) or getattr(b, "id", None) for b in banks}
        if settings.hindsight_bank_id in ids:
            print(f"Bank '{settings.hindsight_bank_id}' already exists - nothing to do.")
            return 0

    print(f"Creating bank '{settings.hindsight_bank_id}' ...")
    try:
        profile = client.create_bank(
            bank_id=settings.hindsight_bank_id,
            name="Nexora Technologies - Audit Memory (DEMO)",
            mission=MISSION,
            retain_mission=RETAIN_MISSION,
            reflect_mission=REFLECT_MISSION,
            observations_mission=OBSERVATIONS_MISSION,
            # Range is 1-5 (verified from DispositionTraits: Ge(1), Le(5)).
            disposition_skepticism=5,
            disposition_literalism=5,
            disposition_empathy=1,
            enable_observations=True,
            enable_temporal_retrieval=True,
            enable_text_search=True,
            enable_reranking=True,
            background=(
                "Fictional demo organisation. All findings, controls and evidence in "
                "this bank are demo data and tagged demo:true."
            ),
        )
    except Exception as exc:  # noqa: BLE001
        print(f"FAIL: {describe_api_error(exc)}")
        return 1

    print("Created.")
    for field in ("bank_id", "name", "mission", "disposition", "enable_observations"):
        value = getattr(profile, field, None)
        if value is not None:
            text = str(value)
            print(f"  {field:22} = {text[:90]}{'...' if len(text) > 90 else ''}")
    print()
    print("Next: python spike_hindsight.py")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    finally:
        close_client()
