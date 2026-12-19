# RiskFix — Frozen API Contract

**Status: FROZEN at bootstrap. Do not change a field name without all three members agreeing in the group chat.**

This file is the only thing the three members share. If everyone codes to it, the three
modules can be built in parallel with zero merge conflicts and will snap together at integration.

## Ports

| Service | Port | Owner |
|---|---|---|
| Frontend (Vite dev server) | 5173 | Member 1 |
| Backend (Spring Boot) | 8080 | Member 2 |
| AI & Memory service (FastAPI) | 8000 | Member 3 |
| Hindsight API (if self-hosted) | 8888 | Member 3 |
| Hindsight Control Plane UI | 9999 | Member 3 |

Backend must enable CORS for `http://localhost:5173`.

---

## Layer 1 — Backend public API (Member 2 serves, Member 1 consumes)

Base: `http://localhost:8080`

```
POST   /api/documents/upload        multipart/form-data, field name: "file"
         -> 200 { documentId, filename, status, findingsExtracted }
         -> 400 { error, message }

GET    /api/documents               -> [ Document ]
GET    /api/findings                -> [ Finding ]
GET    /api/controls                -> [ Control ]

POST   /api/chat                    { "question": "..." }
         -> 200 ChatResponse

GET    /api/memory/recent?limit=20  -> [ MemoryItem ]     (proxies Member 3)
GET    /api/memory/search?q=access  -> [ MemoryItem ]     (proxies Member 3)

GET    /api/health                  -> { status, aiService, hindsight }
```

### Types

```jsonc
Document {
  "id": 1,
  "filename": "nexora-audit-2024.pdf",
  "uploadedAt": "2026-12-17T10:00:00Z",
  "status": "PROCESSED",          // UPLOADED | PROCESSING | PROCESSED | FAILED
  "pageCount": 12,
  "demoData": true
}

Finding {
  "id": 1,
  "code": "FIND-001",
  "title": "Inconsistent privileged access reviews",
  "description": "...",
  "severity": "HIGH",             // LOW | MEDIUM | HIGH | CRITICAL
  "status": "REMEDIATED",         // OPEN | IN_PROGRESS | REMEDIATED | VERIFIED
  "auditYear": 2024,
  "controlCode": "AC-01",
  "sourceDocumentId": 1,
  "demoData": true
}

Control {
  "id": 1,
  "code": "AC-01",
  "name": "Privileged Access Review",
  "status": "ACTIVE",             // ACTIVE | NEEDS_REVIEW | FAILING
  "lastReviewedAt": "2026-10-01T00:00:00Z",
  "evidenceStatus": "VERIFIED",   // MISSING | PENDING_VERIFICATION | VERIFIED | OUTDATED
  "demoData": true
}

MemoryItem {
  "id": "mem_abc123",
  "text": "FIND-001: privileged access reviews were inconsistent in the 2024 audit.",
  "type": "experience",           // world | experience | observation
  "createdAt": "2026-12-17T10:01:00Z",
  "sourceDocument": "nexora-audit-2024.pdf",
  "tags": ["finding:FIND-001", "control:AC-01", "year:2024"]
}

ChatResponse {
  "answer": "Yes. FIND-001 in the 2024 audit found ...",
  "usedMemory": true,
  "memoriesUsed": [ MemoryItem ],
  "records": [ { "type": "FINDING", "id": "FIND-001", "label": "Inconsistent privileged access reviews" } ],
  "latencyMs": 1840
}
```

`memoriesUsed` is **mandatory and non-negotiable**. It is what puts Hindsight on screen and
carries 25% of the score. If memory recall returns nothing, send `usedMemory: false` and an
empty array — never fake entries.

### Error shape (every non-2xx, from every service)

```jsonc
{ "error": "EXTRACTION_FAILED", "message": "Human-readable reason", "retryable": true }
```

---

## Layer 2 — AI & Memory service API (Member 3 serves, Member 2 consumes)

Base: `http://localhost:8000`. This boundary is HTTP on purpose: Member 2 and Member 3
share **no source files at all**, so they cannot conflict.

```
GET  /health
       -> { status, geminiReachable, hindsightReachable, bankId }
       status is the literal string "ok" when the service is healthy. The backend
       treats "ok" and "UP" as healthy and anything else as DEGRADED.

POST /extract
       { "documentId": 1, "filename": "x.pdf", "text": "<extracted text>" }
       -> { "findings": [ExtractedFinding], "controls": [ExtractedControl], "evidence": [ExtractedEvidence] }

POST /retain
       { "documentId": 1, "filename": "x.pdf", "findings": [...], "controls": [...], "evidence": [...] }
       -> { "memoriesWritten": 7, "memoryIds": ["mem_a", "mem_b"] }

POST /answer
       { "question": "...", "records": { "findings": [Finding], "controls": [Control] } }
       -> { "answer": "...", "usedMemory": true, "memoriesUsed": [MemoryItem], "records": [...] }

GET  /memory/recent?limit=20   -> [ MemoryItem ]
GET  /memory/search?q=access   -> [ MemoryItem ]

GET  /patterns/recurring?min_years=2
       -> RecurringResponse
```

### ADDED after freeze — recurring-finding detection

`GET /patterns/recurring` is an **addition**, agreed after the contract was frozen.
It adds endpoints and types; it changes no existing field, so Members 1 and 2 are not
broken by it. Member 2 proxies it; Member 1 renders it on the dashboard.

```jsonc
RecurringResponse {
  "patterns": [ RecurringFinding ],
  "auditYearsCovered": [2024, 2025, 2026],
  "controlsWithFindings": 3
}

RecurringFinding {
  "controlCode": "BR-04",
  "controlName": null,                      // backend fills this from MySQL
  "auditYears": [2024, 2025, 2026],
  "findingCodes": ["FIND-002", "FIND-007"],
  "occurrences": 3,
  "severityTrend": "HIGH -> CRITICAL",      // or "HIGH (unchanged)", or null
  "latestEvidenceStatus": "PENDING_VERIFICATION",
  "summary": "...",
  "supportingMemories": [ MemoryItem ]      // capped at 4
}
```

A control counts as recurring only when it has findings in two or more distinct audit
years **and** two or more distinct finding codes. The second condition is what
separates a control that failed again (BR-04 as FIND-002 in 2024, FIND-007 in 2026)
from one finding being tracked through remediation (FIND-001 restated in 2025).
Detection is computed from memory tags, never inferred by the model, so a pattern is
never hallucinated. An empty `patterns` list with one audit year covered is a correct
answer, not a failure.

Suggested backend surface: `GET /api/patterns/recurring`, straight proxy.

`ExtractedFinding` / `ExtractedControl` / `ExtractedEvidence` use the same field names as
`Finding` / `Control` above, minus `id`, `sourceDocumentId` and `demoData` (the backend assigns those).

Member 2 passes current DB records into `/answer` so the agent can compare **remembered history**
against **current verified state** — that comparison is the product.

---

## Shared demo data — Nexora Technologies

Every record is fictional. Every row and every memory carries a demo marker.

| Code | Finding | Audit year | Control | Remediation | Current status |
|---|---|---|---|---|---|
| FIND-001 | Inconsistent privileged access reviews | 2024 | AC-01 | Quarterly access reviews introduced | `REMEDIATED`, evidence `VERIFIED` |
| FIND-002 | Missing backup restoration evidence | 2024 | BR-04 | Backup testing procedure updated | `IN_PROGRESS`, evidence `PENDING_VERIFICATION` |
| FIND-003 | Incomplete data retention documentation | 2024 | DR-02 | Retention policy updated, approval pending | `IN_PROGRESS`, evidence `MISSING` |

The three states are deliberately different so one question can show the agent distinguishing
*remediated and verified*, *remediated but unverified*, and *claimed but undocumented*.

**Golden demo question:** "Did we have any previous problems with access control, and are they resolved?"

Expected: recalls FIND-001 from memory, explains the 2024 issue, cites the quarterly-review
remediation, confirms AC-01 evidence is currently verified, and notes that FIND-002's backup
evidence still is not — with every claim traceable to a memory or a record.

---

## Phase 2 — the five locked features (frozen 18 December 2026)

Five features were locked for the final build. Every field below was verified against
`hindsight-client` 1.3.2 and the live `nexora-demo` bank before being written here —
nothing in this section is guessed. Treat it as frozen: if you need a change, raise it
in the issue, don't edit your side quietly.

| # | Feature | Member 3 (ai-memory) | Member 2 (backend) | Member 1 (frontend) |
|---|---|---|---|---|
| F1 | Mental model + timeline | 3 endpoints | proxy | timeline screen |
| F2 | Memory on/off, visible before/after | `useMemory` flag | pass-through + `/compare` | toggle + split view |
| F3 | Evidence decay / remediation trust | scoring | proxy + `controlName` | risk panel |
| F4 | Reflect readiness briefing | `reflect` | proxy | briefing card |
| F5 | Memory provenance chips | — (data already sent) | — | clickable chips |

### F1 — Mental model of the compliance posture

Hindsight maintains a **mental model**: a synthesised, self-updating narrative built from
the bank's memories. Verified on the live bank — `create_mental_model` returns
`{mental_model_id, operation_id}`, content is generated asynchronously, and the body comes
back as **markdown**.

**Important:** `get_mental_model_history` is a real endpoint but returns `[]` on our plan,
so Hindsight does **not** keep version history for us. The timeline is therefore built from
snapshots **we** take after each document upload. Do not build the UI on Hindsight history.

```
Layer 2 (ai-memory, port 8000)
  GET  /memory/model
       -> { id, name, sourceQuery, content, contentFormat: "markdown",
            isStale, lastRefreshedAt, createdAt }
       content may be null while a refresh is still queued.

  POST /memory/model/refresh
       -> { status: "queued", operationId }
       Asynchronous. Poll GET /memory/model; expect 10-30s.

  GET  /memory/model/timeline
       -> [ { snapshotId, capturedAt, afterDocument, content, contentFormat } ]
       Oldest first. One snapshot per document ingested; re-uploading a document
       replaces its snapshot in place rather than adding a duplicate.

       `afterDocument` is the document whose ingest triggered the snapshot. It is
       NOT a claim about what the agent knew at that point: a Hindsight bank is
       cumulative and cannot be rewound, so on a bank that already holds later
       audits an early snapshot will describe them too. Measured on nexora-demo,
       all three snapshots named every finding code and every audit year.

       For a timeline that really does deepen, point HINDSIGHT_BANK_ID at an
       unused bank before the demo run so the bank starts empty. No code change.

Layer 1 (backend, port 8080)
  GET  /api/memory/model            -> same object, passed through
  POST /api/memory/model/refresh    -> same object, passed through
  GET  /api/memory/model/timeline   -> same array, passed through
```

`contentFormat` is `"markdown"` and the content really does contain `##` and `**`.
This is the one place in the app where markdown must be rendered rather than stripped —
the `/answer` plain-prose rule does **not** apply to it.

### F2 — Memory on/off (the visible before/after)

```
Layer 2
  POST /answer
       body gains:  useMemory: boolean   (optional, default true)
       When false: skip recall entirely, answer from `records` only, and return
       usedMemory: false with memoriesUsed: []. Never a stubbed or canned answer.

Layer 1
  POST /api/chat
       body gains:  useMemory: boolean   (optional, default true)

  POST /api/chat/compare        <-- new
       body:  { question }
       -> { question, withMemory: ChatResponse, withoutMemory: ChatResponse }
       Backend calls /answer twice with the same question and the same records,
       once with useMemory true and once false. One request so the UI cannot
       accidentally compare two different questions.
```

### F3 — Evidence decay / remediation trust

A finding whose status claims remediation but whose evidence is `MISSING` or
`PENDING_VERIFICATION`, or whose last verified evidence has gone stale, is
*remediation at risk*. `riskLevel` is derived, never invented.

```
Layer 2
  GET /risk/remediation?stale_after_months=12
      -> { generatedAt, staleAfterMonths,
           atRisk: [ { findingCode, controlCode, claimedStatus, evidenceStatus,
                       lastVerifiedAt, monthsSinceVerified, riskLevel, reason,
                       recurredAs } ] }
      riskLevel:  HIGH | MEDIUM | LOW
      reason:     one plain sentence, traceable to a record or a memory.
                  Assembled deterministically from established facts, with no
                  model call, so it is never markdown and never invented.
      recurredAs: finding code this later reappeared as, or null
      lastVerifiedAt / monthsSinceVerified: null when nothing was ever verified
      controlName: present but always null from this layer, for the backend to
                  fill in; same arrangement as RecurringFinding

Layer 1
  GET /api/risk/remediation
      -> same object; backend adds controlName to each entry from the Control table
         (the AI service does not know control names)
```

### F4 — Audit-readiness briefing (Hindsight `reflect`)

`reflect` is a different operation from `recall`: it synthesises across the bank and
returns `text`, `based_on` provenance and optional `structured_output`.

```
Layer 2
  GET /readiness?target_year=2027
      -> { targetYear, summary,
           controls: [ { controlCode, riskLevel, rationale, evidenceGap,
                         predictedRecurrence } ],
           basedOn: [ MemoryItem ],
           generatedAt }
      predictedRecurrence is a boolean derived from recurrence + severity trend.
      basedOn comes from reflect's own `based_on`, so every claim is traceable.

Layer 1
  GET /api/readiness?targetYear=2027
      -> same object; backend adds controlName to each control entry
```

### F5 — Memory provenance chips

No new endpoints. `POST /api/chat` already returns `memoriesUsed: [MemoryItem]`, where
each item carries `id`, `text`, `type`, `createdAt`, `sourceDocument` and `tags`.
Frontend work only: make each chip open the memory's full text, date, type and source.

### Degradation rules (unchanged, and they still apply)

Every Phase 2 endpoint follows the existing rule: if the AI service is unreachable the
backend returns a well-formed object, never a 500. An empty result must never read as
reassurance, so **"could not reach the AI service" and "genuinely nothing" are told apart**:

| Endpoint | Unreachable | Genuinely empty |
|---|---|---|
| `GET /api/risk/remediation` | `200`, `atRisk: []`, `generatedAt: null` | `200`, `atRisk: []`, real `generatedAt` |
| `GET /api/readiness` | `200`, `controls: []`, `generatedAt: null` | `200`, real `generatedAt` |
| `GET /api/memory/model` | `200`, `id: null` | n/a, a model always has an `id` once built |
| `POST /api/chat/compare` | **`503 AI_SERVICE_UNAVAILABLE`**, `retryable: true` | n/a |

The UI treats a `null` marker as "could not tell" and says so. Compare is the exception
because a half answer (one column of two) would mislead; the UI shows an error state.

The AI service itself returns `503 MEMORY_UNAVAILABLE` when Hindsight cannot be read,
instead of an empty list. The backend must treat that exactly like an unreachable AI
service. **Required of #12**; until it lands the proxies for these endpoints do not
exist yet.
