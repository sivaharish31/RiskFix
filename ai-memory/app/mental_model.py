"""Hindsight's mental model of the bank, plus the timeline we keep ourselves.

A mental model is a narrative Hindsight synthesises from everything in the bank
and rebuilds on demand. It is the strongest "the agent improves over time" signal
we have, because it is not a view we assembled: Hindsight wrote it, and its first
output derived the claimed-versus-verified distinction and the HIGH -> CRITICAL
escalation on its own, unprompted.

VERIFIED AGAINST THE LIVE BANK, because the docs would have misled us:

  * create_mental_model returns {mental_model_id, operation_id} -- NOT `id`.
  * Content is generated asynchronously. It appeared about ten seconds after
    creation; a refresh took a similar time. Until then `content` is null, which
    is a real state the UI has to handle, not an error.
  * refresh_mental_model returns {operation_id, status: "queued"}.
  * get_mental_model_history returns [] on our plan. Hindsight keeps NO version
    history for us -- confirmed by refreshing twice and watching content change
    from 3,784 to 2,882 characters while history stayed empty.
  * Content is markdown, with real ## headings and ** emphasis.

That fifth point is why this module keeps its own snapshots. Building the
timeline on Hindsight's history endpoint would have produced an empty screen.

WHAT THE TIMELINE DOES AND DOES NOT SHOW -- read this before building on it:

A snapshot records the narrative at the moment one document finished ingesting.
It is NOT "what the agent knew after that document", and it cannot be, because a
Hindsight bank is cumulative and cannot be rewound. The mental model synthesises
from everything in the bank, so a snapshot taken after the 2024 audit on a bank
that already holds 2025 and 2026 will describe all three.

Measured on nexora-demo, which has had the demo replayed several times: all three
snapshots named FIND-001 through FIND-009 and all three audit years. The contents
differed (3194 / 3548 / 3192 chars) but showed no progression, because there was
none left to show.

A genuine progression needs a bank that starts empty and is fed one document at a
time. That needs no code: point HINDSIGHT_BANK_ID at an unused bank id before a
demo run and the first snapshot really will know only 2024.

Scoping a model by year tag was considered and rejected: only 58% of memories
carry a year tag, and none of the evidence or policy memories do, so a
year-scoped model would see no evidence status and no control state at all --
precisely the facts the narrative is for.

SNAPSHOTS ARE KEYED BY DOCUMENT, NOT APPENDED BLINDLY:
The demo is re-run often, and the backend's H2 database is in-memory, so the
three documents get re-uploaded every time the backend restarts. Appending would
grow the timeline without bound and show the same document three times. Keyed by
filename, a re-upload replaces that document's snapshot in place, so the timeline
stays three entries in upload order however many times the demo is replayed.
"""

from __future__ import annotations

import json
import logging
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import settings
from .memory import get_client
from .models import MentalModel, MentalModelRefresh, MentalModelSnapshot

log = logging.getLogger(__name__)

# Guards the snapshot file against two requests writing it at once.
_store_lock = threading.Lock()

_cached_model_id: str | None = None


def _parse_dt(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, str) and value:
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    return None


# --------------------------------------------------------------------------
# The model itself
# --------------------------------------------------------------------------
def ensure_model() -> str | None:
    """Return the bank's mental-model id, creating it once if it has none.

    Idempotent on purpose: it lists first and only creates when the bank really
    is empty, so restarting the service never leaves a second model behind.
    """
    global _cached_model_id
    if _cached_model_id:
        return _cached_model_id

    client = get_client()
    if client is None:
        return None

    try:
        existing = client.list_mental_models(bank_id=settings.hindsight_bank_id)
        items = getattr(existing, "items", None) or []
    except Exception:  # noqa: BLE001
        log.exception("list_mental_models failed")
        return None

    for item in items:
        if getattr(item, "name", None) == settings.mental_model_name:
            _cached_model_id = str(getattr(item, "id", "") or "") or None
            if _cached_model_id:
                log.info("Mental model already present: %s", _cached_model_id)
                return _cached_model_id

    # Reuse any model the bank has rather than adding another under a new name.
    if items:
        _cached_model_id = str(getattr(items[0], "id", "") or "") or None
        if _cached_model_id:
            log.info("Reusing the bank's existing mental model: %s", _cached_model_id)
            return _cached_model_id

    try:
        created = client.create_mental_model(
            bank_id=settings.hindsight_bank_id,
            name=settings.mental_model_name,
            source_query=settings.mental_model_query,
            tags=[settings.demo_tag],
        )
    except Exception:  # noqa: BLE001
        log.exception("create_mental_model failed")
        return None

    # The response field is mental_model_id, not id. Getting this wrong fails
    # silently, with every later call looking up None.
    _cached_model_id = str(getattr(created, "mental_model_id", "") or "") or None
    log.info("Created mental model %s for bank %s", _cached_model_id, settings.hindsight_bank_id)
    return _cached_model_id


def get_model() -> MentalModel | None:
    """The narrative as it stands now, or None if there is no model to read."""
    model_id = ensure_model()
    client = get_client()
    if not model_id or client is None:
        return None
    try:
        raw = client.get_mental_model(
            bank_id=settings.hindsight_bank_id, mental_model_id=model_id
        )
    except Exception:  # noqa: BLE001
        log.exception("get_mental_model failed for %s", model_id)
        return None

    data = raw.model_dump(mode="json") if hasattr(raw, "model_dump") else {}
    content = data.get("content")
    return MentalModel(
        id=str(data.get("id") or model_id),
        name=str(data.get("name") or settings.mental_model_name),
        sourceQuery=data.get("source_query"),
        content=content or None,
        isStale=bool(data.get("is_stale")),
        lastRefreshedAt=_parse_dt(data.get("last_refreshed_at")),
        createdAt=_parse_dt(data.get("created_at")),
    )


def refresh_model() -> MentalModelRefresh:
    """Ask Hindsight to rebuild the narrative. Asynchronous: poll get_model()."""
    model_id = ensure_model()
    client = get_client()
    if not model_id or client is None:
        return MentalModelRefresh(status="unavailable", operationId=None)
    try:
        raw = client.refresh_mental_model(
            bank_id=settings.hindsight_bank_id, mental_model_id=model_id
        )
    except Exception:  # noqa: BLE001
        log.exception("refresh_mental_model failed for %s", model_id)
        return MentalModelRefresh(status="failed", operationId=None)

    data = raw.model_dump(mode="json") if hasattr(raw, "model_dump") else {}
    return MentalModelRefresh(
        status=str(data.get("status") or "queued"),
        operationId=data.get("operation_id"),
    )


# --------------------------------------------------------------------------
# Our own timeline
# --------------------------------------------------------------------------
def _store_file() -> Path:
    path = Path(settings.snapshot_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def load_snapshots() -> list[MentalModelSnapshot]:
    """Snapshots oldest first. A missing or unreadable file means none yet."""
    path = Path(settings.snapshot_path)
    if not path.exists():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        log.exception("Could not read snapshots from %s", path)
        return []
    snapshots: list[MentalModelSnapshot] = []
    for entry in raw if isinstance(raw, list) else []:
        try:
            snapshots.append(MentalModelSnapshot.model_validate(entry))
        except Exception:  # noqa: BLE001
            log.warning("Skipping an unreadable snapshot entry")
    return snapshots


def _write_snapshots(snapshots: list[MentalModelSnapshot]) -> None:
    payload = [s.model_dump(mode="json") for s in snapshots]
    try:
        _store_file().write_text(
            json.dumps(payload, indent=2, default=str), encoding="utf-8"
        )
    except OSError:
        log.exception("Could not write snapshots to %s", settings.snapshot_path)


def save_snapshot(content: str, after_document: str | None) -> MentalModelSnapshot:
    """Record the narrative, replacing this document's entry if it has one."""
    snapshot = MentalModelSnapshot(
        snapshotId=str(uuid.uuid4()),
        capturedAt=datetime.now(tz=timezone.utc),
        afterDocument=after_document,
        content=content,
    )
    with _store_lock:
        snapshots = load_snapshots()
        for index, existing in enumerate(snapshots):
            if after_document and existing.afterDocument == after_document:
                # Same document re-uploaded: replace in place so the timeline
                # keeps its order instead of growing a duplicate.
                snapshots[index] = snapshot
                break
        else:
            snapshots.append(snapshot)
        _write_snapshots(snapshots)
    log.info(
        "Snapshot saved after %s (%d chars, %d in the timeline)",
        after_document or "unknown document",
        len(content),
        len(snapshots),
    )
    return snapshot


def snapshot_now(after_document: str | None) -> MentalModelSnapshot | None:
    """Record the current narrative and queue a rebuild. Runs on the request path.

    WHY THIS IS NOT A BACKGROUND TASK -- this cost an afternoon, so it is written
    down. The first version ran a refresh-and-wait in a FastAPI BackgroundTasks
    job. hindsight-client is async underneath and drives it with
    loop.run_until_complete, while its aiohttp session is cached and bound to the
    loop it was created on. Running that from the background task's context left
    the SHARED, process-wide client permanently broken:

        RuntimeError: Timeout context manager should be used inside a task

    Every Hindsight call then failed for the life of the process. Measured on a
    fresh service: /patterns/recurring returned 3 patterns and /risk/remediation
    3 findings; one /retain later, both returned 0. Worst of all, retain itself
    failed, so uploads returned 200 while the agent silently stopped remembering.

    So the snapshot now happens here, on the request thread, and does not wait:

      * snapshot what is stored NOW -- one fast read, no polling
      * then queue the rebuild, which Hindsight runs server-side and returns from
        immediately, so the next upload's snapshot picks up this one's effect

    A snapshot therefore lags its document by one rebuild. Given that the
    timeline cannot show a progression on a cumulative bank anyway -- see the
    note above -- that is an acceptable price for never breaking memory.

    Never move Hindsight calls off the request path again without first making
    the whole service async and using the SDK's a* methods throughout.
    """
    try:
        current = get_model()
        if current is None:
            log.warning("No mental model to snapshot after %s", after_document)
            return None

        snapshot = None
        if current.content:
            snapshot = save_snapshot(current.content, after_document)
        else:
            log.info(
                "Narrative not generated yet; nothing to snapshot after %s",
                after_document,
            )

        # Queue the rebuild so the next snapshot reflects this document.
        result = refresh_model()
        if result.status in {"unavailable", "failed"}:
            log.warning("Rebuild not queued after %s: %s", after_document, result.status)
        return snapshot
    except Exception:  # noqa: BLE001
        # A snapshot must never fail the upload that triggered it.
        log.exception("snapshot_now failed after %s", after_document)
        return None
