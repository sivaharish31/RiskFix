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

## Not yet checked

`/oss/sdks/go`, `/oss/developer/configuration`, the memory-banks and sessions endpoint docs,
and `docs.hindsight.ai`. Look there before using anything beyond retain/recall/reflect.
