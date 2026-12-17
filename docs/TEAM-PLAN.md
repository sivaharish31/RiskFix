# RiskFix — Four-Hour Team Plan

An AI compliance & audit agent that remembers findings across audit years.
Three members, four hours, one demo.

All times are relative to kickoff (T+0). Each member owns exactly one top-level folder and
never edits another member's folder.

---

## 0. The conflict-prevention rules (read first, takes 60 seconds)

### File ownership — absolute

| Path | Owner | Everyone else |
|---|---|---|
| `frontend/**` | Member 1 | Never touch |
| `backend/**` | Member 2 | Never touch |
| `ai-memory/**` | Member 3 | Never touch |
| `docs/**` | Frozen at bootstrap | Change only by group agreement |
| `README.md`, `.gitignore` | Frozen at bootstrap | Change only by group agreement |

Because Member 2 and Member 3 talk over HTTP, **no two members share a single source file**.
A merge conflict in this project is therefore a process mistake, not an accident.

### Branches

```
main                           <- bootstrap commit only, then PR merges
feature/frontend-dashboard     <- Member 1
feature/backend-api            <- Member 2
feature/ai-memory-engine       <- Member 3
```

Nobody pushes to `main` after the bootstrap commit. Nobody merges their own PR without
telling the group.

### Secrets — this repository is public

A key committed here is a key leaked to the world and auto-revoked by the provider.
Keys live in `.env` / `application.properties`, both already gitignored. Commit only
`.env.example` with empty values. Before your first push, run `git status` and read it.

### Rebase, don't merge

```powershell
git fetch origin
git rebase origin/main
```

---

## 1. Bootstrap — T+0 to T+0:20 (all three together, one person drives)

Already done by the time you read this if `docs/` exists on `main`. Otherwise:

1. One person pushes the bootstrap commit to `main`: folder skeleton, `.gitignore`, `README.md`,
   `docs/API-CONTRACT.md`, `docs/HINDSIGHT-NOTES.md`, this file.
2. Everyone else clones and creates their branch from `main`.
3. All three read `docs/API-CONTRACT.md` out loud together and agree to it. **This is the
   single highest-value 10 minutes of the day.** Field names fixed now cost nothing;
   field names fixed at T+3:30 cost the demo.

### Two things to settle in parallel during this window

- **Hindsight Cloud account** — Member 3 signs up at https://ui.hindsight.ai/signup, redeems
  promo code `MEMHACK1218` for $50 in billing, creates the `nexora-demo` bank, gets an API key.
- **Band AI desktop** — the brief requires it for all participants but does not say how.
  Someone messages the organizers now and installs it. Do not lose a requirement mark to silence.

---

## 2. Member 1 — Frontend Developer

**Branch:** `feature/frontend-dashboard`  **Owns:** `frontend/**`  **Port:** 5173

You build the entire UI against mock data first. **You are never blocked by the backend.**
If the backend is late, you still have a working, demoable app with mocks.

### T+0:20 → T+1:00 — Scaffold and shell

```powershell
cd C:\dev\RiskFix
npm create vite@latest frontend -- --template react-ts
cd frontend
npm install
npm install -D tailwindcss @tailwindcss/vite
npm install react-router-dom lucide-react
```

**Deliverables:**
- `frontend/src/types.ts` — every type from `API-CONTRACT.md`, typed exactly.
- `frontend/src/api/client.ts` — one function per contract endpoint, reading
  `import.meta.env.VITE_API_BASE` (default `http://localhost:8080`).
- `frontend/src/mocks/demoData.ts` — the three Nexora findings and three controls from the contract.
- `frontend/src/api/client.ts` honours a `VITE_USE_MOCKS=true` flag.
- App shell: sidebar nav (Dashboard / Documents / Controls / Chat / Memory Center), header, routing.

**Done when:** `npm run dev` serves a navigable five-page shell with mock data on screen.

### T+1:00 → T+2:00 — Dashboard, Controls, Upload

**Deliverables:**
- `src/pages/Dashboard.tsx` — stat tiles (open findings, remediated, evidence pending,
  documents ingested), a findings-by-status breakdown, and a "recurring findings" callout area.
- `src/pages/Controls.tsx` — table: code, name, status, last reviewed, evidence status.
  Colour-code `evidenceStatus`: `VERIFIED` green, `PENDING_VERIFICATION` amber,
  `MISSING`/`OUTDATED` red.
- `src/pages/Documents.tsx` — drag-and-drop upload, file-type guard (PDF/DOCX), progress state,
  success state showing `findingsExtracted`, and a real error state rendering `{error, message}`.
- `src/components/` — `StatTile`, `StatusBadge`, `Loading`, `ErrorState`, `EmptyState`.

**Done when:** every page renders loading, empty, error and populated states. Judges score UX at 15%;
a spinner that never resolves loses more marks than a missing feature.

### T+2:00 → T+3:00 — Chat with visible memory (your highest-value screen)

**Deliverables:**
- `src/pages/Chat.tsx` — question input, answer bubble, in-flight state.
- `src/components/MemoryPanel.tsx` — renders `memoriesUsed` **beneath every answer**:
  each memory's text, type badge, tags, and source document.
- `src/components/SourceChips.tsx` — renders `records` as clickable chips
  (`FIND-001`, `AC-01`) that deep-link to the Controls page.
- A visible `usedMemory` indicator: "Answered using 4 recalled memories" vs
  "No prior memory — answering from this document only".

That last indicator is the before/after the brief asks for. Make it unmissable.

### T+3:00 → T+3:30 — Memory Center

**Deliverables:**
- `src/pages/MemoryCenter.tsx` — search box hitting `/api/memory/search`, a list of everything
  the agent remembers, grouped by type (`world` / `experience` / `observation`), with tag filters
  and timestamps.
- An empty state that reads "No memories yet — upload an audit report" so the demo's first
  screen tells the story.

### T+3:30 → T+4:00 — Integration

Flip `VITE_USE_MOCKS=false`, point at the live backend, fix the mismatches, verify every
loading and error path against the real API, responsive pass at 1280px and 768px.

### What you need from others

From Member 2 only: a reachable `http://localhost:8080` serving the contract. Nothing else, ever.

---

## 3. Member 2 — Backend Developer

**Branch:** `feature/backend-api`  **Owns:** `backend/**`  **Port:** 8080

You are the orchestrator. You own persistence, document text extraction, and the request flow.
You do **not** write a single line of Gemini or Hindsight code — that is Member 3, over HTTP.

### T+0:20 → T+1:00 — Spring Boot and schema

Generate at https://start.spring.io into `backend/`: Java 21, Maven,
dependencies **Spring Web, Spring Data JPA, MySQL Driver, Validation, Lombok**.

**Deliverables:**
- `backend/src/main/resources/application.properties.example` (committed, no secrets) and
  `application.properties` (gitignored) with `spring.jpa.hibernate.ddl-auto=update`.
  **Skip Flyway today** — migration tooling is not scored and costs 30 minutes.
- Entities in `com.riskfix.entity`: `Document`, `Finding`, `Control`, `Evidence`.
  Every entity gets a `demoData` boolean, defaulted true.
- Repositories in `com.riskfix.repository`.
- `data.sql` seeding the exact Nexora rows from `API-CONTRACT.md`.
- `CorsConfig` allowing `http://localhost:5173`.
- `GlobalExceptionHandler` returning the contract's `{error, message, retryable}` for every throw.

**Done when:** `mvn spring-boot:run` starts and `GET /api/findings` returns the three seeded findings.

### T+1:00 → T+2:00 — Document ingestion

Add to `pom.xml`: `org.apache.pdfbox:pdfbox:3.0.3`, `org.apache.poi:poi-ooxml:5.3.0`.

**Deliverables:**
- `service/TextExtractionService` — PDFBox for `.pdf`, POI `XWPFDocument` for `.docx`.
  Reject anything else with a clear 400. Guard empty/scanned PDFs: if extracted text is under
  ~200 characters, return `{error:"NO_TEXT_EXTRACTED"}` rather than sending noise to the LLM.
- `controller/DocumentController` — `POST /api/documents/upload`, multipart field `file`,
  a size cap (10 MB), persisting `Document` with status transitions.
- `GET /api/documents`, `GET /api/findings`, `GET /api/controls`.

**Done when:** uploading a real PDF returns a `documentId` and the extracted text is in the DB.

### T+2:00 → T+3:00 — Wire to the AI & Memory service

**Deliverables:**
- `service/AiMemoryClient` — a `RestClient`/`WebClient` bean pointed at
  `riskfix.ai-service.url=http://localhost:8000`, with a **20-second timeout** and a
  typed failure path. One method per Layer 2 endpoint in the contract.
- Ingestion pipeline on upload: extract text → `POST /extract` → **validate** the returned
  findings (non-empty code, known severity enum, known status enum; drop and log anything
  malformed — never persist unvalidated LLM output) → save to MySQL → `POST /retain`.
- Proxy endpoints `GET /api/memory/recent` and `/api/memory/search` straight through to Member 3.
- `GET /api/health` reporting whether the AI service and Hindsight are reachable.

**Critical:** if the AI service is down, upload must still succeed with
`status: PROCESSED, findingsExtracted: 0` and a logged warning. A dead sidecar must never
produce a 500 on the demo machine.

### T+3:00 → T+4:00 — Chat orchestration and hardening

**Deliverables:**
- `controller/ChatController` → `POST /api/chat`: load current findings and controls from MySQL,
  send `{question, records}` to `POST /answer`, map the response to `ChatResponse`, pass
  `memoriesUsed` through **unmodified**.
- Request/response logging with timings.
- A `README` section in `backend/` with the exact run command and required env vars.

### What you need from others

- From Member 3 (by T+2:00): `http://localhost:8000/health` returning 200 and `/extract`
  returning the contract shape — even stubbed with hardcoded output at first, so you can wire
  the pipeline before their real logic lands.
- From Member 1: nothing.

---

## 4. Member 3 — AI & Memory Developer (you)

**Branch:** `feature/ai-memory-engine`  **Owns:** `ai-memory/**`  **Port:** 8000

You carry 25% of the score directly and most of the 30% innovation mark. The service is
**Python/FastAPI** because Hindsight ships no Java SDK — see `docs/HINDSIGHT-NOTES.md`.

### T+0:20 → T+1:00 — The Hindsight spike (do nothing else)

Your only job this hour is proving retain and recall work end to end, however crudely.

```powershell
cd C:\dev\RiskFix\ai-memory
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install fastapi uvicorn hindsight-client google-genai python-dotenv pydantic
```

**Deliverables:**
- `ai-memory/.env.example` — `HINDSIGHT_API_KEY=`, `HINDSIGHT_BASE_URL=`, `HINDSIGHT_BANK_ID=nexora-demo`,
  `GEMINI_API_KEY=`.
- `ai-memory/spike_hindsight.py` — writes one memory, recalls it, prints the result.
- `ai-memory/app/memory.py` — thin wrapper: `retain_memory()`, `recall_memories()`,
  `list_recent()`, each returning our `MemoryItem` shape.
- `ai-memory/app/main.py` — FastAPI app with `GET /health` reporting
  `geminiReachable`, `hindsightReachable`, `bankId`.

**Done when** the spike prints a recalled memory. **Then immediately post in the group chat:
"Hindsight confirmed working, port 8000 is up."** Member 2 is waiting on exactly that.

**Also by T+1:00, ship stub versions** of `/extract`, `/retain` and `/answer` returning
contract-shaped hardcoded data, so Member 2 can build their pipeline against a live service
while you write the real logic. This single move removes the project's worst dependency.

### T+1:00 → T+2:00 — Gemini extraction

**Deliverables:**
- `ai-memory/app/extraction.py` — `POST /extract` for real. Prompt Gemini with the document text
  and a strict JSON schema for findings, controls and evidence. Use the SDK's structured-output
  / `response_schema` mode rather than parsing prose.
- **Retry on invalid JSON** (one reparse attempt, then a repair prompt, then fail cleanly with
  `{error:"EXTRACTION_FAILED", retryable:true}`). The brief explicitly asks that the agent
  handle function-calling errors — this is where you earn that.
- Never invent a finding code, control code, date or citation that is not in the source text.
  If the document does not state a severity, return `null`, not a guess.

**Done when:** feeding a real Nexora audit PDF's text returns three structured findings.

### T+2:00 → T+3:00 — Memory ingestion and recall (the scored core)

**Deliverables — `app/ingestion.py`, `POST /retain`:** turn each extracted item into a Hindsight
`retain` call with:
- `content` — a self-contained sentence that makes sense with no surrounding context:
  *"In the 2024 Nexora audit, FIND-001 found privileged access reviews were inconsistent across Q1–Q3."*
- `document_id` — the source document, making re-upload an **upsert** rather than a duplicate.
- `tags` — `finding:FIND-001`, `control:AC-01`, `year:2024`, `type:finding|remediation|evidence`,
  `demo:true`. **Tags are visibility scoping in Hindsight** — a memory is only recalled if its
  tags intersect the recall filter, so this scheme is load-bearing, not cosmetic.
- `metadata` — `severity`, `status`, `auditYear`, `sourceFilename`.
- Memory type is **not settable on retain** — Hindsight classifies memories into
  `world` / `experience` / `observation` itself and we read the type back on recall.
  Our own classification (finding / remediation / evidence / policy) therefore rides in
  the `kind:` tag and in metadata.

**Deliverables — `app/recall.py`, `POST /answer`:**
1. `recall(query=question, bank_id, tags=[...], budget="mid")`.
2. Build a prompt with three clearly separated blocks: **remembered history** (Hindsight),
   **current verified state** (the `records` the backend sent), and the question.
3. Instruct Gemini to distinguish historical findings, recorded remediation, and independently
   verified current evidence — and to say plainly when evidence is unverified.
4. Return `memoriesUsed` with the real recalled items and `usedMemory` accordingly.
   **If recall returns nothing, return an empty array and `usedMemory: false`.** Never fabricate.
5. `GET /memory/recent` and `/memory/search` for the Memory Center.

### T+3:00 → T+3:40 — Recurring-finding detection

**Deliverable — `app/patterns.py`:** recall across audit years by tag, group by `control` tag,
and flag any control with findings in two or more years as recurring. Surface it in the
dashboard payload. This is the clearest "the agent improves over time" signal a judge can see
in ten seconds, and it is pure differentiation from a generic chatbot.

### T+3:40 → T+4:00 — Integration support

Sit with Member 2, verify the full upload → extract → retain → ask → recall loop on real files,
and confirm `memoriesUsed` reaches the screen intact.

### What you need from others

- From Member 2 (by T+2:00): the real `POST /extract` call arriving with genuine extracted text.
- From Member 1: nothing.

---

## 5. Integration and demo — T+4:00 onward

### Startup order

```powershell
# Terminal 1
cd C:\dev\RiskFix\ai-memory; .\.venv\Scripts\Activate.ps1; uvicorn app.main:app --port 8000

# Terminal 2
cd C:\dev\RiskFix\backend; mvn spring-boot:run

# Terminal 3
cd C:\dev\RiskFix\frontend; npm run dev
```

Check `http://localhost:8080/api/health` before anything else. If it reports both services
reachable, the stack is live.

### The 60-second demo script — rehearse it twice, out loud

1. **Memory Center is empty.** Ask the golden question. The agent gives a generic, unhelpful
   answer and the UI says "No prior memory". *This is the before.*
2. Upload `nexora-audit-2024.pdf`. Three findings appear. Memory Center fills.
3. Upload `nexora-remediation-2025.docx`. Remediation memories appear.
4. Ask the **same question again**. The agent recalls FIND-001, explains the 2024 issue, cites
   the quarterly-review remediation, confirms AC-01 evidence is verified — and volunteers that
   FIND-002's backup evidence is still unverified. Memory panel shows every memory it used.
5. Point at the recurring-findings callout.

The gap between step 1 and step 4 **is the pitch**. Everything else is supporting cast.

### Pull requests — T+4:00

Each member, on their own branch:

```powershell
git add .
git status
git commit -m "feat(<area>): <what it does>"
git push -u origin <your-branch>
gh pr create --base main --title "..." --body "..."
```

Merge order, to keep `main` runnable: **Member 3 → Member 2 → Member 1**
(dependencies merge before dependants). Nobody merges without saying so in the group chat.

---

## 6. Deliverables checklist

| Item | Owner | Notes |
|---|---|---|
| GitHub repo, clean and documented | All | README with setup, architecture, Hindsight explanation |
| Live demo to judges | All | Rehearsed twice, three terminals pre-started |
| Demo video of the agent working | Member 1 | Screen recording of the 60-second script |
| Written explanation of Hindsight usage | Member 3 | Bank, tags, retain/recall, memory types |
| Public YouTube team video (content contest) | Assign now | Must be publicly linkable, not Drive |
| Article + social post | Assign now | See the hard rules below |

### Content contest — disqualification rules, read them twice

- **No "hackathon" anywhere** — not in the title, the body, or the hashtags. Instant disqualification.
- No `#Hackathon`, no student-related hashtags.
- English, publicly linkable. A Google Drive link is **not acceptable** for the article or video.
- Frame it as engineering: *"Building an audit agent that remembers findings across years."*
  Write about the retain/recall design and the recurring-finding detection, not the event.

Assign an owner for this at T+0:20 and have them draft during integration downtime,
not at T+3:50.

---

## 7. If you are running out of time

Cut in this order. Protect the memory story at all costs — it is 25% of the score and the
entire reason the project exists.

1. Cut recurring-finding detection (Member 3, T+3:00 block).
2. Cut the Documents list page and evidence entity.
3. Cut DOCX support; demo with PDF only.
4. Cut MySQL for H2 in-memory (`spring.datasource.url=jdbc:h2:mem:riskfix`) — one line, and
   it removes all database setup risk on the demo machine.
5. **Never cut:** Hindsight retain/recall, the `memoriesUsed` panel, or the before/after demo.
