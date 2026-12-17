# RiskFix

**An AI compliance and audit agent that remembers findings across audit years.**

Most compliance tooling forgets. Every audit cycle starts from a blank page, last year's
findings live in a PDF nobody reopens, and the same control fails three years running before
anyone notices the pattern. RiskFix ingests audit reports, policies and evidence, retains what
it learns in persistent memory, and answers questions using that history — distinguishing what
was *found*, what was *claimed as remediated*, and what has actually been *verified*.

Ask it "did we have previous problems with access control, and are they resolved?" and it
recalls the 2024 finding, cites the remediation, confirms the current evidence state, and
tells you which related evidence is still unverified.

## How Hindsight memory is used

[Hindsight](https://hindsight.ai) is the agent's long-term memory. It is not a cache and it is
not a vector store bolted on the side — it is where the product's value lives.

- **One bank** (`nexora-demo`) acts as the organisation's audit brain.
- **retain** — every extracted finding, remediation action and evidence observation is stored as
  a self-contained memory, tagged `finding:<code>`, `control:<code>`, `year:<n>` and typed as a
  `world` fact, an `experience`, or an `observation`. `document_id` makes re-ingestion an upsert
  rather than a duplicate.
- **recall** — questions are answered from memories recalled by tag and semantic query, merged
  with the current verified state from MySQL, so the agent can compare remembered history
  against present reality.
- **Recurring findings** are detected by recalling across audit years and grouping by control.

Every answer returns the exact memories it used, and the UI renders them beneath the response —
so the memory is auditable, not a claim.

## Architecture

```
React + TypeScript + Tailwind  (:5173)
            |  REST
Spring Boot + MySQL            (:8080)   orchestration, persistence, PDF/DOCX extraction
            |  REST
FastAPI AI & Memory service    (:8000)   Gemini extraction + Hindsight retain/recall
            |
      Hindsight Cloud                    persistent agent memory
```

The AI and memory layer is a Python service because Hindsight ships official Python, Node and Go
clients but no Java client — see [docs/HINDSIGHT-NOTES.md](docs/HINDSIGHT-NOTES.md). The HTTP
boundary also means the backend and memory modules share no source files.

| Layer | Technology |
|---|---|
| Frontend | React, TypeScript, Tailwind CSS, Vite |
| Backend | Java 21, Spring Boot, Spring Data JPA |
| Database | MySQL |
| Document processing | Apache PDFBox, Apache POI |
| AI & memory service | Python, FastAPI |
| LLM | Google Gemini |
| Persistent memory | Hindsight (Vectorize / Hindsight AI) |

## Repository layout

```
frontend/    React application          (Member 1)
backend/     Spring Boot API            (Member 2)
ai-memory/   FastAPI AI & memory service (Member 3)
docs/        Frozen API contract, team plan, Hindsight notes
```

## Documentation

- [docs/API-CONTRACT.md](docs/API-CONTRACT.md) — frozen interfaces between all three modules
- [docs/TEAM-PLAN.md](docs/TEAM-PLAN.md) — hour-by-hour build plan and ownership rules
- [docs/HINDSIGHT-NOTES.md](docs/HINDSIGHT-NOTES.md) — verified Hindsight SDK and API facts

## Running locally

Requires Node 20+, Java 21, Maven, Python 3.11+, MySQL 8, a Gemini API key and a Hindsight API key.

```powershell
# AI & memory service
cd ai-memory
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env   # then fill in your keys
uvicorn app.main:app --port 8000

# Backend
cd backend
Copy-Item src\main\resources\application.properties.example src\main\resources\application.properties
mvn spring-boot:run

# Frontend
cd frontend
npm install
npm run dev
```

Then open http://localhost:5173 and check http://localhost:8080/api/health.

## Demo data

All seeded records describe a fictional company, **Nexora Technologies**, and are marked with
`demoData: true` in the API and a `demo:true` tag in memory. No real audit data, no real
company, no invented evidence.

## Security

This repository is public. API keys belong in `.env` and `application.properties`, both
gitignored. Only `.env.example` and `application.properties.example` are committed, with empty
values. The Gemini key is used exclusively server-side and is never sent to the browser.
