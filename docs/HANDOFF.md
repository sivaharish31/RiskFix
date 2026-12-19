# Handoff — changes made to `backend/` and `frontend/` by Member 3

**Date:** 18 December 2026
**Made by:** Member 3 (AI & Memory) on branch `fix/integration-blockers`
**Why:** Both blockers stopped integration dead, and neither owner was available with
the deadline the same evening. These are the smallest changes that unblock the demo.

Both owners should **read this and confirm the change**, then take back ownership of
their folder. Nothing here was redesigned — only the specific lines named below.

---

## 1. `backend/` — null severity no longer drops a finding

**Owner:** Member 2 · **Files:** `service/DocumentService.java`, `service/DocumentServiceTest.java`

### What was wrong

`isValidExtractedFinding` required a non-null, parseable `severity` AND `status`. The AI
service deliberately returns `null` for any field a document does not state — it never
invents a value. Verified against the real demo documents:

| Document | What extraction returns |
|---|---|
| `nexora-audit-2024` | severity **HIGH/HIGH/MEDIUM**, status OPEN |
| `nexora-remediation-2025` | severity **`null` for all three**, status REMEDIATED / IN_PROGRESS / IN_PROGRESS |
| `nexora-audit-2026` | severity CRITICAL/HIGH/LOW, status OPEN |

So every finding in the 2025 remediation report was dropped. **Step 2 of the demo did
nothing to MySQL** — FIND-001 never became REMEDIATED, and the before/after that the
whole memory story rests on never appeared.

The 27 passing tests did not catch it because they only covered an *invalid* severity
(`SUPER_BAD_SEVERITY`), never a *null* one.

### What changed

Three edits, all in `DocumentService`:

1. **`isValidExtractedFinding`** — a null severity or status is now valid. Only a value
   that is **present and unparseable** makes a finding invalid.
2. **Update branch** — `setSeverity` / `setStatus` are now guarded by a null check, so a
   remediation report takes the new status while keeping the severity the original audit
   established.
3. **Insert branch** — a finding code never seen before still needs both fields, because
   the columns are `NOT NULL`. It is now skipped with a warning naming the code, instead
   of throwing a constraint violation that would fail the whole upload.

### Tests added (suite is now 29, was 27)

- `remediationWithNullSeverityUpdatesStatusAndKeepsSeverity` — the demo's middle step:
  asserts status becomes REMEDIATED, severity stays HIGH, auditYear moves to 2025.
- `newFindingWithNullSeverityIsSkipped` — the `NOT NULL` guard.

Verified: `./mvnw clean test` → **29 tests, 0 failures, 0 errors, 0 skipped**, and a clean
`./mvnw -DskipTests package` produces a 77 MB executable boot jar (86 bundled libs). The
earlier package failure really was just a locked JAR from a running process.

### Member 2 — please confirm

- [ ] Agree with requiring severity/status on insert but not on update.
- [ ] Decide whether `Finding.severity` should instead become nullable, so a remediation
      report uploaded *first* still lands. Current behaviour skips it with a warning.
      Not needed for the documented demo order; worth it for robustness.

---

## 2. `frontend/` — API base is now configurable

**Owner:** Member 1 · **Files:** `src/App.tsx`, `.env.example` (new)

### What was wrong

`src/App.tsx:14` was `const API = "http://localhost:8080"`. A deployed page would only
ever call **the visitor's own machine**, so any deploy was permanently stuck in demo mode.

### What changed

```ts
const API = import.meta.env.VITE_API_URL ?? "http://localhost:8080";
```

One line. Unset, it falls back to the local backend, so `npm run dev` still works with no
setup. `frontend/.env.example` documents the variable.

Verified: `tsc -b` clean, `npm run build` exit 0 (1,322 kB / 372 kB gzipped), and the
override confirmed end to end — building with `VITE_API_URL` set inlines that URL into
the bundle, building without it keeps the localhost fallback.

### Member 1 — please confirm

- [ ] Agree with the variable name `VITE_API_URL`.
- [ ] **`GET /api/findings` now returns an empty list on a cold start.** The seeder was
      changed to seed the three *controls* only — findings arrive via document upload.
      This is correct and intended (it is what makes the before/after real), but the
      dashboard needs a deliberate empty state so it does not look broken before the
      first upload.

---

---

## 3. `backend/` — runs with no database installed (`h2` profile)

**Owner:** Member 2 · **Files:** `pom.xml`, `src/main/resources/application-h2.properties` (new)

No MySQL, no Docker and no WSL exists on the machine the stack was integrated on, so the
backend could not start at all and the full stack had **never once run end to end**.

- H2 moved from `test` to `runtime` scope.
- New `application-h2.properties`: H2 database (file-backed since section 5; it started
  in-memory), `MODE=MySQL` so SQL behaviour
  matches the real datasource, H2 console enabled, and `AI_SERVICE_URL` / `PORT` readable
  from the environment so the same profile works on a deploy host.

**MySQL remains the default.** `application.properties.example` is untouched. Run with
`-Dspring-boot.run.profiles=h2`; see `docs/RUN-LOCAL.md`.

### Member 2 — please confirm

- [ ] Agree with shipping an H2 profile alongside the MySQL default.
- [ ] `pageCount` is `null` on every uploaded document — never set in the upload pipeline.
      The frontend displays it. Cosmetic, but it shows.

---

## 4. `backend/` — health status mismatch, and CORS on 5174

**Owner:** Member 2 · **Files:** `controller/HealthController.java`, `config/CorsConfig.java`

**Health.** The AI service returns `status: "ok"` (FastAPI convention); `HealthController`
compared against `"UP"`, so the dashboard read **"AI service: DEGRADED" while everything
was healthy**. The contract named the field but never its value — my gap as its author.
The backend now accepts `"ok"` and `"UP"`, and `docs/API-CONTRACT.md` pins the value down.

**CORS.** Only `http://localhost:5173` was allowed. Vite silently moves to 5174 when 5173
is taken, and the whole app then looks like the backend is down. Origins are now a property
`riskfix.cors.allowed-origins`, defaulting to both ports and overridable with
`CORS_ALLOWED_ORIGINS` on a deploy host. Exact origins, never `*`.

---

## 5. `backend/` — demo data no longer dies with the process (`h2` profile)

### What was wrong

The `h2` profile used `jdbc:h2:mem:`, so every restart emptied the database. It happened
four times in one afternoon of integration work, and each recovery costs about a minute
of Gemini extraction per document. Before a demo, that minute does not exist.

### What changed

`backend/src/main/resources/application-h2.properties`, one line:

```diff
-spring.datasource.url=jdbc:h2:mem:riskfix;DB_CLOSE_DELAY=-1;MODE=MySQL
+spring.datasource.url=jdbc:h2:file:${H2_FILE:./data/riskfix};MODE=MySQL;AUTO_SERVER=TRUE
```

The file lands in `backend/data/`, now gitignored. `AUTO_SERVER` lets the H2 console
attach while the app holds the file. `H2_FILE` overrides the path for anyone launching
the jar from somewhere other than `backend/`.

**The test profile is untouched and still in-memory**, so tests stay isolated and leave
no file behind.

Verified: uploaded a document, killed the backend, restarted it, and the document, its
findings and all five controls were still there — with no duplicate control codes across
three starts. `mvnw test` → 29/29 green.

A side benefit at demo time: deleting `backend/data/riskfix.mv.db` is now a clean reset.

### Member 2 — please confirm

1. The MySQL profile is unaffected; this only touches `h2`. Switching the demo to real
   MySQL is still your call (#13).
2. `backend/data/` is gitignored. If you would rather it sat elsewhere, say so.
3. **Upload order currently rewrites history** — see the known issue below. That one is
   yours and it is not trivial.

### Known issue found while verifying this — upload order rewrites status

`DocumentService` upserts a finding with whatever the newest document says, regardless of
which audit year that document describes. Uploading the 2024 audit *after* the 2025
remediation report silently rolls `FIND-001` back from `REMEDIATED/2025` to `OPEN/2024`.

Measured: after uploading 2024 → 2025 → 2026 the three findings read correctly; after a
later re-upload of the 2024 audit they all read `OPEN/2024` again.

For the demo this only means uploading in chronological order. For a judge who uploads an
old report last, the agent appears to forget a remediation it had already recorded — which
is the one thing this product must not do. A fix would compare `auditYear` before
overwriting status, and ignore a document that describes an earlier period than the one
already recorded.

---

## First successful end-to-end run — 18 December 2026

Stubs off, against the real Hindsight bank `nexora-demo`.

| Step | Result |
|---|---|
| `GET /api/health` | `{"status":"UP","aiService":"UP","hindsight":"UP"}` |
| Upload `nexora-audit-2024.pdf` | PROCESSED, 3 findings — PDFBox path |
| Upload `nexora-remediation-2025.docx` | PROCESSED, 3 findings — POI path |
| FIND-001 after step 2 | **severity HIGH preserved, status REMEDIATED, year 2025** |
| Upload `nexora-audit-2026.pdf` | PROCESSED, 3 findings |
| `GET /api/patterns/recurring` | DR-02 `MEDIUM -> HIGH`, BR-04 `HIGH -> CRITICAL`, AC-01 `HIGH -> LOW`; `controlName` enriched from the database |
| `POST /api/chat` | `usedMemory: true`, 8 memories, 11 source records, FIND-001 recalled with remediation separated from verified evidence, no markdown artifacts |
| `GET /api/memory/recent` + `/search` | 20 records with text, dates and tags |
| Frontend on 5174 | Dashboard, controls, findings and memory all render real data |

The AI service and backend were both exercised over HTTP, not through tests.

### Member 1 — one more thing

On a **first** load the dashboard shows the offline fallback (3 findings dated 2024) even
though the backend is up and every request returns 200, while the header still says
"Backend connected". A reload shows the real data. Not blocking, but a judge could see
2024 numbers. Reload before demoing and check FIND-001 reads **2025**.

## Still to do when you are both back

### Member 2 — `backend/`
1. Review and confirm both items above.
2. **A MySQL run has still never happened.** The `h2` profile unblocked local work, but
   nobody has started the app against real MySQL. Worth one run before the demo.
   For a backend deploy, the datasource still needs to read `DATABASE_URL` from the
   environment — `application.properties` is gitignored, so a deploy host gets no config
   file at all. The `h2` profile already reads `AI_SERVICE_URL` and `PORT` this way.
3. Port 3308 is non-standard. Fine locally, but say so in the README.

### Member 1 — `frontend/`
1. Review and confirm both items above.
2. Empty state for findings before the first upload.
3. `GET /api/patterns/recurring` is live and unconsumed — this is the recurring-findings
   callout, and the clearest "the agent improves over time" signal a judge sees. Nine
   fields per pattern including `severityTrend` (a display-ready string such as
   `"HIGH -> CRITICAL"`) and up to 4 `supportingMemories`.
4. `records` and `usedMemory` from the chat response are still unused. Source chips under
   an answer would be a nice addition; `memoriesUsed` already covers the scoring need.
5. The offline fallback document names do not match the real files in
   `ai-memory/demo-data/`.
6. The 1.3 MB chunk warning is fine for a local demo.

### Whole team
1. ~~A real end-to-end run has never happened~~ — **done on 18 December**, see above.
   Still untested: the backend against real MySQL, and anything deployed.
2. **Content deliverables have no owner**: the article, one social post per member, and
   one public YouTube team video. Rules worth re-reading — any article or post mentioning
   "hackathon" in the title or body, hashtags included, is **disqualified**. No
   student-related hashtags. English, publicly linkable, and a Google Drive link is not
   acceptable for the article or video.
3. **Band AI desktop** is a stated requirement with no stated usage — still unconfirmed
   with the organizers. Ask alongside: is the demo video the same as the contest video,
   or two separate deliverables? The brief lists them as separate bullets.
4. `demo-data/` currently lives under `ai-memory/`, which is Member 3's folder, but
   Member 2 reads those files. Moving it to a top-level `demo-data/` is a two-minute
   change if that feels wrong — but it needs agreeing, not doing unilaterally.
