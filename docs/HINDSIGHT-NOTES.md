# Hindsight — verified facts (read before writing memory code)

Checked against the official docs on 2026-12-17. **Do not invent endpoints or SDK methods.**
If something is not in this file, look it up rather than guessing.

## The docs have moved

The hackathon brief lists `hindsight.vectorize.io` and `ui.hindsight.vectorize.io`.
Those **301-redirect to `hindsight.ai`**, which the project README confirms is the same
project's new home.

| Brief says | Actually resolves to |
|---|---|
| https://hindsight.vectorize.io/ | https://hindsight.ai/oss/ |
| https://github.com/vectorize-io/hindsight | https://github.com/hindsightai/hindsight |
| https://ui.hindsight.vectorize.io | https://ui.hindsight.ai (signup: /signup) |

Redeem the `MEMHACK1218` promo code ($50 credit) in the billing section after registering.

## There is no Java SDK

Documented clients: **Python**, **Node.js/TypeScript**, **Go**, a **CLI**, and the **REST API**.
No Java client appears anywhere in the docs.

| Client | Install | Import |
|---|---|---|
| Python | `pip install hindsight-client` | `from hindsight_client import Hindsight` |
| Node/TS | `npm install @vectorize-io/hindsight-client` | `HindsightClient` |
| Go | `go get github.com/vectorize-io/hindsight/hindsight-clients/go` | — |
| Server (self-host) | `pip install hindsight-api` then `hindsight-api` | — |

**This is why the AI & Memory module is a Python service, not Java.** It uses the official
Python SDK instead of hand-rolling REST calls from Spring with an unconfirmed auth header format.

## The three operations

- **retain** — store what happened
- **recall** — search it back
- **reflect** — reason over it

A **bank** is an isolated memory store: "one brain for one user, agent, or project".
RiskFix uses one bank: `nexora-demo`.

Memory types: `world` (facts), `experience`, `observation`, plus mental models and pages.

### retain

`content` is the only required field. Also available: `context`, `timestamp`, `metadata`
(string key/value map), `document_id` (makes retain an **upsert**), `update_mode`
(`replace` default, or `append`), `tags`, `entities`, `observation_scopes`.

### recall

`query` is required. Useful parameters: `types` (`world` / `experience` / `observation`),
`budget` (`low` / `mid` default / `high`), `max_tokens` (default 4096), `tags`, `tags_match`
(`any` / `all` / `any_strict` / `all_strict` / `exact`), `temporal_window`, `rerank`, `trace`.

Results carry `text`, `type`, `context`, `metadata`, `tags`, `entities`, `document_id` —
which maps cleanly onto our `MemoryItem` type.

**Tags are visibility scoping, not decoration:** a memory is only returned if its tags
intersect the recall request's tag filter. Get the tag scheme right or recall returns nothing.

### Minimal verified example

```python
from hindsight_client import Hindsight

client = Hindsight(base_url="http://localhost:8888")
client.retain(bank_id="my-bank", content="Alice works at Google as a software engineer")
client.recall(bank_id="my-bank", query="What does Alice do?")
```

## REST API (the fallback, if the Python route somehow fails)

OpenAPI spec: https://hindsight.ai/oss/openapi.json — "Hindsight HTTP API (1.3.2)", Apache 2.0.

Base URL: `https://hindsight.ai/v1/default/...` hosted, or `http://localhost:8888` self-hosted.

```
POST /v1/default/banks/{bank_id}/memories          # retain, body field: items[]
POST /v1/default/banks/{bank_id}/memories/recall   # recall, body field: query
GET  /v1/default/banks/{bank_id}/memories/list
GET  /v1/default/banks/{bank_id}/graph
GET  /version
GET  /health
```

Auth is an `authorization` header, optional on self-hosted servers. The exact value format
(`Bearer <key>` or bare) was **not confirmed in the docs** — check `openapi.json` before
relying on it against Cloud.

## Cloud vs self-hosted

- **Cloud** (recommended for the demo): sign up at https://ui.hindsight.ai/signup, create a bank,
  point the client at the Cloud API URL with your key. Nothing to operate.
- **Self-hosted on Windows without Docker**: `pip install hindsight-api` then `hindsight-api`.
  Uses an embedded Postgres (pg0) by default — fine for a demo, the docs say it is not for production.
  Needs PostgreSQL 14+ with pgvector for a real deployment, plus an LLM API key.
- Docker is recommended but not required:
  `docker run -it --pull always -p 8888:8888 -p 9999:9999 -e HINDSIGHT_API_LLM_API_KEY=... images.hindsight.ai/hindsight:latest`

**Decision for the hackathon: use Hindsight Cloud.** Self-hosting burns setup time we do not have,
and the $50 promo credit covers the event. Keep `pip install hindsight-api` as the offline fallback
only if Cloud signup blocks.

## Hindsight issues TWO different API keys — this will bite you

Confirmed by hitting both services on 2026-12-17. The docs do not make this obvious
and the UI hands out the wrong one easily.

| Key type | Works against | Serves |
|---|---|---|
| **Inference key** | `https://inference.hindsight.ai/v1` | embeddings + rerank models only |
| **Cloud API key** | `https://api.hindsight.ai` | retain / recall / reflect — **what we need** |

Using an inference key against the Cloud API returns:

```
HTTP 403 - This API key is scoped to the inference API and cannot access the
Hindsight Cloud API. Create a Hindsight Cloud key, or use this key against the
inference endpoint.
```

`spike_hindsight.py` detects this case and prints the fix.

### Is `inference.hindsight.ai/v1` relevant to RiskFix?

**No.** It is an OpenAI-compatible gateway serving Hindsight's own infrastructure
models — 7 of them, all `embedding` or `rerank` class (`hs-embed-1`,
`embeddinggemma-2`, `hs-decide-1-flash`, `hs-rerank-1`, …). There is **no chat or
text-generation model on it**, so it cannot replace Gemini. Hindsight Cloud uses it
internally to power recall; we never call it directly and
`HINDSIGHT_BASE_URL` stays `https://api.hindsight.ai`.

## Verified against the installed SDK (hindsight-client 1.3.2)

Signatures below were read from the installed package, not the prose docs. Where the two
disagree, these win.

```python
Hindsight(base_url, api_key=None, timeout=300.0, user_agent=None, max_attempts=3)

client.retain(bank_id, content, timestamp=None, context=None, document_id=None,
              metadata=None, entities=None, tags=None, update_mode=None,
              retain_async=False, observation_scopes=None, strategy=None)
    -> RetainResponse(success, bank_id, items_count, var_async, operation_id,
                      operation_ids, usage)

client.recall(bank_id, query, types=None, max_tokens=4096, budget='mid', tags=None,
              tags_match='any', rerank=None, temporal_window=None, ...)
    -> RecallResponse(results=[RecallResult], trace, entities, chunks, source_facts)

client.list_memories(bank_id, type=None, search_query=None, limit=100, offset=0,
                     tags=None, tags_match=None, document_id=None, state=None)
    -> ListMemoryUnitsResponse(items=[MemoryUnitListItem], total, limit, offset)

client.reflect(bank_id, query, budget='low', response_schema=None, tags=None, ...)
client.get_version()
```

**Four things the prose docs do not make obvious:**

1. **`retain()` returns no memory id.** `RetainResponse` carries `success` and
   `items_count` only. Use the `document_id` you supplied as your stable reference.
2. **There is no `memory_type` parameter on retain.** Hindsight derives the fact type
   itself. Do not try to force `world` / `experience` / `observation` on write.
3. **`list_memories()` exists**, so the Memory Center does not need raw REST calls.
4. **The field names differ between responses:** `RecallResult` has `.type`,
   `.mentioned_at` and `.metadata`; `MemoryUnitListItem` has `.fact_type`, `.var_date`
   and `.metadata`. Normalise both into our `MemoryItem`.

Also present and potentially useful: `reflect()` (reason over memory, accepts a
`response_schema`), mental models, directives, knowledge banks and `retain_batch()`.
`reflect()` is worth a look for recurring-finding detection.

## Learned from the first live run (all stubs off)

Confirmed working end to end on 2026-12-17: Gemini extraction, Hindsight retain,
recall, and answer synthesis. Four things worth knowing before you touch this code.

### 1. Disposition traits are 1-5, not 1-10

`DispositionTraits` validates `Ge(1), Le(5)`. Passing 8 returns a bare
`HTTP 422 - message='unknown'` with no field name, which is hard to diagnose.
The bank is created with skepticism 5, literalism 5, empathy 1 — skepticism matters
here, because an auditor must not treat *recorded as remediated* as *evidence verified*.

### 2. One retained fact becomes many memories

Hindsight rewrites what you retain into structured facts and stores most things
**twice** — once as a `world` fact and once as an `observation`, often with a
`| When: ... | Where: ...` suffix. 16 retained items became 62 memories, and a single
recall returned **73 results**.

Consequences:
- `memoriesUsed` must be deduped and capped or the UI is a wall of near-identical text.
  `dedupe_memories()` strips the structured suffix and collapses duplicates;
  `MEMORY_DISPLAY_LIMIT` (default 8) caps what the UI sees, while
  `MEMORY_PROMPT_LIMIT` (default 40) is what the model sees. Answer quality depends on
  the wide set; the UI depends on the narrow one.
- Recall results arrive already ranked by `scores.final`, so "first occurrence wins"
  is the correct dedupe rule.

### 3. You must pass `timestamp` on retain

Without it every memory is stamped with today's date, so a 2024 finding looks like it
happened during the demo and cross-year detection cannot work. Findings are stamped at
the close of their audit year; controls and evidence use `lastReviewedAt` / `observedAt`
where the document states one. After this fix the bank held memories stamped 2024 and
2025, including exact dates Hindsight extracted from the text (e.g. 2025-10-14).

### 4. `document_id` upsert works

Re-ingesting the same two documents **with the same `document_id`** rewrote 16 memories
rather than adding 16 more.

**Caveat, measured later, since fixed:** through the backend, `document_id` used to be built
from the backend's own document id, which increments on every upload, so uploading the same
file twice stored its memories twice (133 to 151 memories across one afternoon of re-seeds).
Measured on Hindsight: the same `document_id` replaces a memory, even when the content
changes; a different id with identical content stores a duplicate. The key is now built from
the **filename** (`ingestion.document_ref`, case and surrounding whitespace ignored), so a
re-upload replaces its own memories. Verified by retaining one probe file under three backend
ids, one with changed evidence status: 10 memories each time, no growth.

Memories written **before** that change keep their old `doc:<number>:` keys, so the first
re-seed after it adds one more set; every re-seed after that adds nothing. Recall
deduplicates, so answers are unaffected. Hindsight cannot delete memories, so the only
clean way to drop the old set is a fresh bank (see issue #29, item C).

### Gemini extraction notes

- Returns `null` rather than guessing when a document does not state a field — the 2024
  audit yields no `evidenceStatus`, the 2025 report yields no `severity`. The backend
  must merge records by `code` across documents rather than expecting one complete row.
- It returns **partial dates** ("2025-08" for "August 2025"). Strict parsing rejected
  those and silently dropped a real evidence record; `models.py` now widens a partial
  date to the start of the stated month or year, while still rejecting actual garbage.

## Not yet checked

`/oss/sdks/go`, `/oss/developer/configuration`, the memory-banks and sessions endpoint docs,
and `docs.hindsight.ai`. Look there before using anything beyond retain/recall/reflect.
