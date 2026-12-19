"""Hindsight wrapper — the agent's persistent memory.

Every call and every field name here was verified against the installed
`hindsight-client` 1.3.2 by inspecting the real signatures and response models,
not from the prose docs. See docs/HINDSIGHT-NOTES.md.

Verified surface used here:
    Hindsight(base_url, api_key=None, timeout=300.0, max_attempts=3)
    .retain(bank_id, content, timestamp=, context=, document_id=, metadata=,
            tags=, update_mode=, ...) -> RetainResponse(success, bank_id, items_count, ...)
    .recall(bank_id, query, types=, max_tokens=, budget=, tags=, tags_match=, ...)
            -> RecallResponse(results=[RecallResult(id, text, type, context,
               document_id, metadata, tags, mentioned_at, occurred_start, ...)])
    .list_memories(bank_id, limit=, offset=, tags=, tags_match=, type=, search_query=)
            -> ListMemoryUnitsResponse(items=[MemoryUnitListItem(id, text, fact_type,
               var_date, document_id, metadata, tags, ...)], total, limit, offset)
    .get_version() -> VersionResponse

RULES:
  * Never fabricate a memory. If recall returns nothing, return an empty list.
  * Tags are visibility scoping in Hindsight, not decoration: a memory is only
    returned if its tags intersect the recall request's tag filter. The tag scheme
    below is load-bearing.
  * Hindsight classifies memories into world / experience / observation itself.
    We do not set the type on retain; we read it back on recall.
"""

from __future__ import annotations

import asyncio
import inspect
import logging
import re
import threading
from datetime import datetime, timezone
from typing import Any

from .config import settings
from .models import MemoryItem, MemoryType

log = logging.getLogger(__name__)


class MemoryUnavailableError(RuntimeError):
    """Hindsight could not be read. Distinct from "the bank holds nothing".

    Endpoints that derive an answer purely from stored memories (recurring
    findings, remediation risk) must not turn this into an empty result: an
    unreachable memory that reads as "nothing at risk" is the one failure a
    compliance tool cannot afford. They raise it, and main.py maps it to a 503.
    """

try:  # pragma: no cover - import guard
    from hindsight_client import Hindsight  # type: ignore

    HINDSIGHT_SDK_AVAILABLE = True
except Exception:  # noqa: BLE001
    Hindsight = None  # type: ignore[assignment]
    HINDSIGHT_SDK_AVAILABLE = False


_client: Any | None = None


def describe_api_error(exc: Exception) -> str:
    """Turn a hindsight_client ApiException into one readable line.

    The SDK raises with the server's JSON detail buried in a long traceback;
    during a four-hour build the message is the only part that matters.
    """
    status = getattr(exc, "status", None)
    body = getattr(exc, "body", None) or getattr(exc, "data", None)
    detail = None
    if isinstance(body, (str, bytes)):
        try:
            import json

            parsed = json.loads(body)
            detail = parsed.get("detail") if isinstance(parsed, dict) else None
        except Exception:  # noqa: BLE001
            detail = body if isinstance(body, str) else None
    elif isinstance(body, dict):
        detail = body.get("detail")
    parts = [p for p in (f"HTTP {status}" if status else None, detail or str(exc)) if p]
    return " - ".join(parts)


class _LoopBoundClient:
    """Run every Hindsight call on ONE dedicated event loop, from any thread.

    hindsight-client is async underneath. Its sync methods do
    asyncio.get_event_loop().run_until_complete(...) on whichever thread calls
    them, while the aiohttp session is cached and bound to the loop it was first
    used on. FastAPI runs sync endpoints on a pool of worker threads, so a call
    from any thread other than the first fails with

        RuntimeError: Timeout context manager should be used inside a task

    It stays hidden because anyio reuses an idle worker thread for serial
    requests, so one-at-a-time testing always passes; two requests in flight at
    once -- a dashboard loading several screens -- do not. The same mechanism
    broke every memory call in #26, and for a long time the failure was logged
    and turned into an empty result.

    So the proxy owns one loop on one thread, maps each sync method to the SDK's
    async twin (`recall` -> `arecall`) and submits it there. Calls from many
    threads still run concurrently on that loop; none can land on the wrong one.
    """

    def __init__(self, real: Any) -> None:
        self._real = real
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(
            target=self._loop.run_forever, name="hindsight-loop", daemon=True
        )
        self._thread.start()

    def _submit(self, coro: Any) -> Any:
        return asyncio.run_coroutine_threadsafe(coro, self._loop).result()

    def __getattr__(self, name: str) -> Any:
        attr = getattr(self._real, name)
        twin = getattr(self._real, "a" + name, None)
        if callable(attr) and twin is not None and inspect.iscoroutinefunction(twin):
            return lambda *args, **kwargs: self._submit(twin(*args, **kwargs))
        return attr

    def close(self) -> None:
        try:
            self._submit(self._real.aclose())
        finally:
            self._loop.call_soon_threadsafe(self._loop.stop)


def get_client() -> Any | None:
    """Return a cached Hindsight client, or None if it cannot be constructed."""
    global _client
    if _client is not None:
        return _client
    if not HINDSIGHT_SDK_AVAILABLE:
        log.warning("hindsight-client is not installed; memory operations disabled")
        return None
    try:
        _client = _LoopBoundClient(
            Hindsight(  # type: ignore[misc]
                base_url=settings.hindsight_base_url,
                api_key=settings.hindsight_api_key,
                timeout=settings.request_timeout_s,
            )
        )
    except Exception:  # noqa: BLE001
        log.exception("Could not construct the Hindsight client")
        return None
    return _client


# --------------------------------------------------------------------------
# Tag scheme — the single source of truth
# --------------------------------------------------------------------------
def build_tags(
    *,
    finding_code: str | None = None,
    control_code: str | None = None,
    audit_year: int | None = None,
    kind: str | None = None,
    evidence_status: str | None = None,
) -> list[str]:
    """Build the tag list for a memory.

    `kind` is our own classification: finding | remediation | evidence | policy.
    It is ours, not Hindsight's — Hindsight derives its own fact type.

    `evidence_status` is the verification state the document stated. Hindsight rewrites
    retained text into its own facts and can drop the status word ("verified"), but it
    copies tags onto every fact it derives, so the status is carried as a tag too.
    """
    tags = [settings.demo_tag]
    if finding_code:
        tags.append(f"finding:{finding_code}")
    if control_code:
        tags.append(f"control:{control_code}")
    if audit_year:
        tags.append(f"year:{audit_year}")
    if kind:
        tags.append(f"kind:{kind}")
    if evidence_status:
        tags.append(f"evidence:{evidence_status}")
    return tags


# --------------------------------------------------------------------------
# Normalisation
# --------------------------------------------------------------------------
def _parse_dt(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value
    if isinstance(value, str) and value:
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            pass
    return datetime.now(tz=timezone.utc)


_METADATA_SUFFIX = re.compile(r"\s*\|\s*(When|Where|Involving)\s*:.*$", re.IGNORECASE)


def _dedupe_key(text: str) -> str:
    """Normalise a memory's text so near-duplicates collapse.

    Hindsight appends structured context ("| When: ... | Where: ...") and often
    stores the same fact as both a `world` fact and an `observation`. For display
    those are one thing, not two.
    """
    stripped = _METADATA_SUFFIX.sub("", text)
    return " ".join(stripped.lower().split()).rstrip(".")


def dedupe_memories(items: list[MemoryItem]) -> list[MemoryItem]:
    """Collapse near-duplicates, keeping the highest-ranked of each.

    Relies on recall returning results already ordered by `scores.final`, so the
    first occurrence of a key is the best one.
    """
    seen: set[str] = set()
    unique: list[MemoryItem] = []
    for item in items:
        key = _dedupe_key(item.text)
        if not key or key in seen:
            continue
        seen.add(key)
        unique.append(item)
    return unique


def _as_memory_type(raw: Any) -> MemoryType:
    try:
        return MemoryType(str(raw or "experience").lower())
    except ValueError:
        return MemoryType.EXPERIENCE


def _recall_result_to_item(result: Any) -> MemoryItem:
    """RecallResult -> our contract's MemoryItem."""
    metadata = getattr(result, "metadata", None) or {}
    return MemoryItem(
        id=str(getattr(result, "id", "") or "unknown"),
        text=(getattr(result, "text", "") or "").strip(),
        type=_as_memory_type(getattr(result, "type", None)),
        createdAt=_parse_dt(
            getattr(result, "mentioned_at", None)
            or getattr(result, "occurred_start", None)
        ),
        sourceDocument=(
            metadata.get("sourceFilename")
            or getattr(result, "document_id", None)
        ),
        tags=list(getattr(result, "tags", None) or []),
    )


def list_item_to_memory(item: Any) -> MemoryItem:
    """MemoryUnitListItem -> our contract's MemoryItem.

    Note the different field names: `fact_type` not `type`, `var_date` not `timestamp`.
    """
    metadata = getattr(item, "metadata", None) or {}
    source = metadata.get("sourceFilename") if isinstance(metadata, dict) else None
    return MemoryItem(
        id=str(getattr(item, "id", "") or "unknown"),
        text=(getattr(item, "text", "") or "").strip(),
        type=_as_memory_type(getattr(item, "fact_type", None)),
        createdAt=_parse_dt(
            getattr(item, "var_date", None)
            or getattr(item, "mentioned_at", None)
            or getattr(item, "updated_at", None)
        ),
        sourceDocument=source or getattr(item, "document_id", None),
        tags=list(getattr(item, "tags", None) or []),
    )


# --------------------------------------------------------------------------
# retain / recall / list
# --------------------------------------------------------------------------
def retain_memory(
    *,
    content: str,
    tags: list[str] | None = None,
    metadata: dict[str, str] | None = None,
    document_id: str | None = None,
    context: str | None = None,
    update_mode: str | None = None,
    timestamp: datetime | str | None = None,
) -> str | None:
    """Store one memory. Returns our document_id reference, or None on failure.

    `RetainResponse` carries no memory id (its fields are success, bank_id,
    items_count, operation_id, usage), so the stable reference we hand back is the
    `document_id` we supplied. That id also makes retain an upsert, so re-uploading
    a document updates its memories instead of duplicating them.
    """
    client = get_client()
    if client is None:
        return None

    kwargs: dict[str, Any] = {
        "bank_id": settings.hindsight_bank_id,
        "content": content,
    }
    if tags:
        kwargs["tags"] = tags
    if metadata:
        # Hindsight metadata values are strings; drop empties rather than send "".
        kwargs["metadata"] = {
            k: str(v) for k, v in metadata.items() if v not in (None, "")
        }
    if document_id:
        kwargs["document_id"] = document_id
    if context:
        kwargs["context"] = context
    if update_mode:
        kwargs["update_mode"] = update_mode
    if timestamp is not None:
        # Without this Hindsight stamps the memory with today's date, which makes
        # every 2024 finding look like it happened during the demo. Audit year is
        # the whole point of recurring-finding detection.
        kwargs["timestamp"] = timestamp

    try:
        response = client.retain(**kwargs)
    except Exception as exc:  # noqa: BLE001
        log.error(
            "Hindsight retain failed for document_id=%s: %s",
            document_id,
            describe_api_error(exc),
        )
        log.debug("retain traceback", exc_info=True)
        return None

    if getattr(response, "success", True) is False:
        log.error("Hindsight retain reported success=false for %s", document_id)
        return None

    return document_id or "retained"


def recall_memories(
    *,
    query: str,
    tags: list[str] | None = None,
    tags_match: str = "any",
    types: list[str] | None = None,
    budget: str = "mid",
    max_tokens: int = 4096,
) -> list[MemoryItem]:
    """Recall memories relevant to a query. Returns [] when nothing is found.

    Never pads or invents results — an empty list is a legitimate answer and the
    API surfaces it honestly as usedMemory: false.
    """
    client = get_client()
    if client is None:
        return []

    kwargs: dict[str, Any] = {
        "bank_id": settings.hindsight_bank_id,
        "query": query,
        "budget": budget,
        "max_tokens": max_tokens,
    }
    if tags:
        kwargs["tags"] = tags
        kwargs["tags_match"] = tags_match
    if types:
        kwargs["types"] = types

    try:
        response = client.recall(**kwargs)
    except Exception as exc:  # noqa: BLE001
        log.error(
            "Hindsight recall failed for query=%r: %s", query[:80], describe_api_error(exc)
        )
        log.debug("recall traceback", exc_info=True)
        return []

    results = getattr(response, "results", None) or []
    items = [_recall_result_to_item(result) for result in results]
    found = [item for item in items if item.text]
    deduped = dedupe_memories(found)
    log.info(
        "recall(%r) -> %d results, %d after dedupe",
        query[:80],
        len(found),
        len(deduped),
    )
    return deduped


def list_recent(limit: int = 20) -> list[MemoryItem]:
    """List recent memories for the Memory Center, newest first."""
    client = get_client()
    if client is None:
        return []

    try:
        response = client.list_memories(
            bank_id=settings.hindsight_bank_id,
            limit=limit,
            tags=[settings.demo_tag],
            tags_match="any",
        )
    except Exception as exc:  # noqa: BLE001
        log.error("Hindsight list_memories failed: %s", describe_api_error(exc))
        log.debug("list_memories traceback", exc_info=True)
        return []

    items = [list_item_to_memory(item) for item in (getattr(response, "items", None) or [])]
    found = dedupe_memories([item for item in items if item.text])
    found.sort(key=lambda item: item.createdAt, reverse=True)
    return found[:limit]


def search_memories(query: str, limit: int = 20) -> list[MemoryItem]:
    """Keyword/semantic search for the Memory Center search box."""
    return recall_memories(query=query, tags=[settings.demo_tag])[:limit]


def hindsight_reachable() -> bool:
    """Can we actually USE Hindsight? Never raises, never spends credit.

    `get_version()` answers unauthenticated on the hosted service, so a bare
    version probe would report green with no API key configured. We require both
    credentials and a live endpoint before claiming reachable.
    """
    if not settings.hindsight_configured:
        return False
    client = get_client()
    if client is None:
        return False
    try:
        client.get_version()
        return True
    except Exception:  # noqa: BLE001
        log.debug("Hindsight version probe failed", exc_info=True)
        return False


def close_client() -> None:
    """Release the client's HTTP session on shutdown (it holds an aiohttp pool)."""
    global _client
    if _client is None:
        return
    try:
        _client.close()
    except Exception:  # noqa: BLE001
        log.debug("Error closing the Hindsight client", exc_info=True)
    finally:
        _client = None
