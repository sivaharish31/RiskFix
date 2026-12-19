# RiskFix

**An AI compliance and audit agent that remembers findings across audit years.**

Most compliance tooling forgets. Every audit cycle starts from a blank page, last year's
findings live in a PDF nobody reopens, and the same control fails three years running before
anyone notices the pattern. RiskFix ingests audit reports, remediation logs and evidence,
retains what it learns in persistent memory, and answers questions using that history,
distinguishing what was *found*, what was *claimed as remediated*, and what has actually been
*verified*.

Ask it "did we have any previous problems with access control, and are they resolved?" and it
recalls the 2024 finding, cites the remediation, confirms the current evidence state, and
tells you which related evidence is still unverified. Switch memory off and the same question
gets a generic answer: that before-and-after is a screen in the product.

> **Demo data only.** Every record describes a fictional company, Nexora Technologies. There
> is no real audit data, no real company and no invented evidence.

## What runs today

Said plainly, because overclaiming is the easiest thing to catch.

| | |
|---|---|
| Demonstrated on | The **H2 profile**, locally, with all three services running on one machine |
| Not deployed | The team decided a hosted deployment was not needed. `docs/DEPLOY.md` is kept for reference only |
| MySQL | The default datasource. The schema migration and startup validation were verified against MySQL 8.4 on 19 December 2026 (see `docs/RUN-LOCAL.md`). The demo itself ran on H2 |
| Models and memory | Google Gemini for extraction and answers; Hindsight Cloud for memory. Both need your own API keys |
| Seed data | Three fictional documents in `ai-memory/demo-data/` |

## Architecture

```mermaid
flowchart LR
  UI["React + TypeScript frontend<br/>:5173"] -->|REST| BE["Spring Boot backend<br/>:8080"]
  BE -->|REST| AI["FastAPI AI and memory service<br/>:8000"]
  BE --- DB[("H2 file DB for the demo, MySQL by default<br/>current, verified state")]
  AI -->|extract, answer| GEM["Gemini"]
  AI -->|retain, recall, reflect, mental model| HS[("Hindsight bank nexora-demo<br/>the agent's memory")]
```

**The split that matters.** The relational database holds what is *currently true and
verified*: documents, findings, controls, evidence. Hindsight holds what the organisation has
*experienced over time*. They are never merged into one store, because a compliance agent that
conflates the two will tell you a control is fine because somebody once wrote down that it was
fixed. The answer prompt keeps them in two physically separate blocks (remembered history, and
current verified state) and forbids blurring them.

The AI and memory layer is a Python service because Hindsight ships official Python,
TypeScript and Go clients but no Java client (see `docs/HINDSIGHT-NOTES.md`). The HTTP boundary
also means the backend and memory modules share no source files.

| Layer | Technology |
|---|---|
| Frontend | React, TypeScript, Tailwind CSS, Vite |
| Backend | Java 21, Spring Boot, Spring Data JPA, Flyway |
| Database | H2 (file-backed, `h2` profile) or MySQL 8 |
| Document processing | Apache PDFBox, Apache POI |
| AI and memory service | Python, FastAPI |
| LLM | Google Gemini |
| Persistent memory | Hindsight (Vectorize) |

## How Hindsight memory is used

[Hindsight](https://hindsight.vectorize.io/) is the agent's long-term memory. It is not a
cache and not a vector store bolted on the side: it is where the product's value lives. One
bank, `nexora-demo`, acts as the organisation's audit brain. These are the operations the
product uses and why.

- **`retain`.** Every extracted finding, remediation action and evidence observation is
  written to the bank as a self-contained memory with scoping tags such as
  `finding:FIND-001`, `control:AC-01`, `year:2024`, `kind:finding` and `demo:true`, **and the
  document's own event date as the timestamp**. That timestamp is the most important line in
  the codebase: ingestion time is not event time, and without it three years of audit history
  collapse into a single instant. Re-ingestion with the *same* `document_id` is an upsert. The
  backend assigns a new `doc:<id>` per upload, so uploading the same file twice stores it
  twice; recall deduplicates, so answers are unaffected.
- **`recall`.** Tags are visibility scoping in Hindsight, not labels: a memory comes back only
  if its tags intersect the recall filter, so `control:BR-04` plus `year:2026` is a lookup, not
  a scan. Results are deduplicated before use (16 retained items became 62 memories, and one
  recall returned 73). Recalled history is kept strictly apart from current verified state in
  the answer prompt.
- **`reflect`.** Synthesis *across* the bank rather than retrieval from it, under a response
  schema, for the audit-readiness briefing. `based_on` makes every claim traceable to
  memories. A non-obvious detail: reflect is called with the mental model **excluded**,
  because otherwise it answers from the model and cites no memories (measured: 0 memories,
  2 controls, 5.0 s with the model; 133 memories, 3 controls, 10.4 s without). Reflect is also
  not stable run to run, so the deterministic risk module sets a floor: reflect may rate a
  control worse than the floor, never better.
- **Mental model.** Hindsight's self-updating narrative of Nexora's compliance posture. We
  snapshot it after each document is ingested. The limit, stated honestly: a Hindsight bank is
  cumulative and cannot be rewound, so the snapshots do **not** show what the agent knew at
  each date.
- **Memory off.** `useMemory: false` skips recall entirely and answers from the current
  records alone, with the same prompt rules and no history. The before-and-after comparison is
  therefore fair rather than a strawman.
- **Bank configuration.** `ai-memory/bootstrap_bank.py` sets a mission and disposition for
  audit work: **skepticism 5/5** (a remediation *recorded as done* is not evidence that it was
  *independently verified*), **literalism 5/5**, observations on, temporal retrieval on.
- **Derived, not asked.** Remediation risk and `predictedRecurrence` are computed
  deterministically from the data with **no model call**. A prediction a model was simply told
  to make is not something a compliance tool should publish.
- **What we deliberately did not do.** The relational database is *not* the agent's memory.

Every answer returns the exact memories it used, and the UI renders them as chips beneath the
response, so the memory is auditable rather than a claim.

### What Hindsight derived on its own

Asked for a mental model of the compliance posture, Hindsight separated *claimed* from
*verified* without being told to: it described access control (AC-01) as **"Independently
Verified"** and backup restoration (BR-04) as **"Unverified/Failed"**, and attributed the
`HIGH` to `CRITICAL` escalation to the recurrence. You can read the live text yourself:

```powershell
Invoke-RestMethod http://localhost:8000/memory/model
```

## Quickstart

Requires Node 20+, Java 21, Python 3.11+, a Gemini API key and a Hindsight **Cloud** API key.
**No database install is needed**: the backend has an `h2` profile. Run each service in its own
terminal, from the repository root. Windows PowerShell shown; `docs/RUN-LOCAL.md` has the long
version.

```powershell
# 1. AI and memory service (port 8000). Create the venv and install once:
python -m venv ai-memory\.venv
ai-memory\.venv\Scripts\python.exe -m pip install -r ai-memory\requirements.txt
Copy-Item ai-memory\.env.example ai-memory\.env      # then fill in GEMINI_API_KEY and HINDSIGHT_API_KEY
ai-memory\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir ai-memory --port 8000

# 2. Backend (port 8080)
.\backend\mvnw.cmd -f backend\pom.xml spring-boot:run "-Dspring-boot.run.profiles=h2" "-Dspring-boot.run.jvmArguments=-Djdk.net.unixdomain.tmpdir=$PWD\backend\target\afunix"

# 3. Frontend (port 5173)
npm --prefix frontend install
npm --prefix frontend run dev
```

Then open <http://localhost:5173> and check <http://localhost:8080/api/health>, which should
read `{"status":"UP","aiService":"UP","hindsight":"UP"}`.

The `jdk.net.unixdomain.tmpdir` flag is required on some Windows profiles and harmless
elsewhere; without it the backend can die at startup with `Unable to establish loopback
connection`, which looks like a port conflict and is not one (explained in `docs/RUN-LOCAL.md`).

Seed the demo in one command once all three services are up:

```powershell
.\scripts\demo-reset.ps1 -Clean
```

It uploads the three documents in the order that makes the memory story land (2024 audit,
2025 remediation report, 2026 audit), asserts what each step must establish, and exits
non-zero if anything is off. The 60-second walkthrough is in
[content/DEMO-SCRIPT.md](content/DEMO-SCRIPT.md).

## Repository layout

```
frontend/               React application
backend/                Spring Boot API
ai-memory/              FastAPI AI and memory service
ai-memory/demo-data/    The three fictional Nexora documents (PDF, DOCX and text)
docs/                   API contract, run and deploy notes, Hindsight notes, hand-off log
scripts/                demo-reset.ps1: one-command reset-and-seed with assertions
content/                Article, social posts, demo script, link register
```

## Documentation

- [docs/API-CONTRACT.md](docs/API-CONTRACT.md): the frozen interfaces between all three modules
- [docs/RUN-LOCAL.md](docs/RUN-LOCAL.md): running the whole stack, including real MySQL
- [docs/HINDSIGHT-NOTES.md](docs/HINDSIGHT-NOTES.md): verified Hindsight SDK and API facts
- [docs/HANDOFF.md](docs/HANDOFF.md): cross-folder changes and the reasoning behind each
- [docs/TEAM-PLAN.md](docs/TEAM-PLAN.md): the build plan and ownership rules
- [content/DEMO-SCRIPT.md](content/DEMO-SCRIPT.md): the 60-second demo, beat by beat

## Security

This repository is public. API keys belong in `.env` and `application.properties`, both
gitignored; only `.env.example` and `application.properties.example` are committed, with empty
values. The Gemini key is used exclusively server-side and is never sent to the browser.
