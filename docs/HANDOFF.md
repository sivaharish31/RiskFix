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

## Still to do when you are both back

### Member 2 — `backend/`
1. Review and confirm both items above.
2. **MySQL is required to start the app.** H2 is `test` scope only, so `spring-boot:run`
   fails without MySQL on port 3308. This is the single thing blocking a backend deploy —
   a managed MySQL plus a profile that reads `DATABASE_URL` would fix it.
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
1. **A real end-to-end run has never happened** — Spring Boot ↔ AI service ↔ Hindsight,
   stubs off. Blocked on MySQL. This is the biggest remaining risk, ahead of deployment.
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
