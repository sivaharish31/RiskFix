# Running the whole stack locally

Verified end to end on 18 December 2026: three documents uploaded through the real
pipeline (PDFBox/POI → Gemini → H2 → Hindsight), with recall, recurring patterns and
chat all answering from real memory.

## No database to install

The backend ships an **`h2` profile** that runs on a **file-backed** H2 database in
`backend/data/` (gitignored), so nothing has to be installed. MySQL is still the default —
see `application.properties.example` — and this profile is for local development, the
demo, and any host without a managed MySQL.

Data **survives a restart**. To reset the backend's records, stop it and delete
`backend/data/riskfix.mv.db`. That does **not** reset the agent's memory: Hindsight is a
separate store, and a re-upload adds to it (see `HINDSIGHT-NOTES.md`). Set `H2_FILE` to an
absolute path if you launch the jar from somewhere other than `backend/`.

## Start the three services

Each in its own terminal, from the repository root.

**1. AI & memory service** (port 8000)

```powershell
ai-memory\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir ai-memory --port 8000
```

Needs a `.env` in the repository root with `GEMINI_API_KEY` and `HINDSIGHT_API_KEY`, and
the three `STUB_*` flags set to `false`. Check it with `curl http://localhost:8000/health`
— you want `"geminiReachable": true` and `"hindsightReachable": true`.

**2. Backend** (port 8080)

```powershell
.\backend\mvnw.cmd -f backend\pom.xml spring-boot:run "-Dspring-boot.run.profiles=h2" "-Dspring-boot.run.jvmArguments=-Djdk.net.unixdomain.tmpdir=$PWD\backend\target\afunix"
```

Check it with `curl http://localhost:8080/api/health` — you want
`{"status":"UP","aiService":"UP","hindsight":"UP"}`.

**3. Frontend** (port 5173, or 5174 if 5173 is taken)

```powershell
npm --prefix frontend install
```

```powershell
npm --prefix frontend run dev
```

CORS allows both 5173 and 5174 by default, so either port works.

## About that `jdk.net.unixdomain.tmpdir` flag

**Windows only, and only on some machines.** Java 18+ backs the NIO selector's wakeup pipe
with an AF_UNIX socket created in the temp directory. Where the temp path resolves to an
8.3 short name — for example `C:\Users\DARKKN~1\AppData\Local\Temp\` — the connect fails:

```
java.io.IOException: Unable to establish loopback connection
Caused by: java.net.SocketException: Invalid argument: connect
        at sun.nio.ch.UnixDomainSockets.connect0(Native Method)
```

Tomcat then cannot open its connector and the app exits with code 1, **before** it ever
serves a request. It looks like a port conflict and is not one: plain TCP binding works
fine, and the database starts cleanly just before it fails.

`sun.nio.ch.PipeImpl.createListener` falls back to TCP loopback only when the AF_UNIX
*bind* fails — here the bind succeeds and the following connect is what breaks, so no
fallback happens. Pointing the flag anywhere else fixes it, and **either state works**:

- the path exists → AF_UNIX succeeds
- the path does not exist → the bind fails and the TCP fallback kicks in

So the flag is safe to pass even after `mvn clean` has removed `target/afunix`. If your
machine is unaffected, the flag changes nothing and can be left in.

## Demo sequence

Upload in this order. It is also the order that makes the memory story land.

| # | File | What it proves |
|---|---|---|
| 1 | `ai-memory/demo-data/nexora-audit-2024.pdf` | PDFBox path. FIND-001/002/003 open against AC-01, BR-04, DR-02 |
| 2 | `ai-memory/demo-data/nexora-remediation-2025.docx` | POI path. FIND-001 becomes REMEDIATED **and keeps its HIGH severity** |
| 3 | `ai-memory/demo-data/nexora-audit-2026.pdf` | FIND-007/008/009, and recurring patterns appear |

Then:

- `GET /api/patterns/recurring` → DR-02 and BR-04 across 2024/2025/2026, AC-01 across
  2024/2026, with severity trends `MEDIUM -> HIGH` and `HIGH -> CRITICAL`
- `POST /api/chat` with *"Did we have any previous problems with access control, and are
  they resolved?"* → recalls FIND-001, states the remediation, and separates it from
  independently verified current evidence

Browse the tables at <http://localhost:8080/h2-console> (JDBC URL
`jdbc:h2:file:./data/riskfix;MODE=MySQL;AUTO_SERVER=TRUE`, user `sa`, no password) to
show a judge the findings really did change in the database.

## Running with real MySQL 8.4

The backend defaults to MySQL (see `application.properties.example`). The H2 profile above
is recommended for demos and local development without a MySQL install. To run against MySQL:

**Prerequisites**

- MySQL 8.4 running on port **3308** (non-default port to avoid colliding with any existing MySQL on 3306)
- Database and user created:

```sql
CREATE DATABASE riskfix_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'riskfix_app'@'127.0.0.1' IDENTIFIED BY 'your-password';
GRANT ALL ON riskfix_db.* TO 'riskfix_app'@'127.0.0.1';
FLUSH PRIVILEGES;
```

**Start the backend** (default profile — no `-Dspring-boot.run.profiles=h2`)

```powershell
.\backend\mvnw.cmd -f backend\pom.xml spring-boot:run `
  "-Dspring-boot.run.jvmArguments=-Djdk.net.unixdomain.tmpdir=$PWD\backend\target\afunix"
```

**Run the Flyway V2 migration** (makes `severity` nullable — required once per fresh database)

```powershell
.\backend\mvnw.cmd -f backend\pom.xml flyway:migrate `
  -Dflyway.user=riskfix_app -Dflyway.password=your-password
```

Then verify:

```powershell
.\backend\mvnw.cmd -f backend\pom.xml flyway:info `
  -Dflyway.user=riskfix_app -Dflyway.password=your-password
```

Expected output — both rows in State Success/Baseline with no Pending rows:

```
| Category  | Version | Description            | Type     | Installed On        | State    |
|           | 1       | << Flyway Baseline >>  | BASELINE | 2026-12-19 11:44:56 | Baseline |
| Versioned | 2       | make severity nullable | SQL      | 2026-12-19 11:44:56 | Success  |
```

Verify `severity` is nullable:

```sql
SELECT IS_NULLABLE, COLUMN_TYPE
FROM information_schema.COLUMNS
WHERE TABLE_NAME = 'findings' AND COLUMN_NAME = 'severity';
-- Expected: IS_NULLABLE=YES, COLUMN_TYPE=enum('CRITICAL','HIGH','LOW','MEDIUM')
```

**Verified on 19 December 2026** against MySQL 8.4.13 on port 3308. Both migrations applied;
`IS_NULLABLE=YES` confirmed. Schema validation (`ddl-auto=validate`) passes on backend startup.

## Known wrinkle for the frontend

On a **first** load the dashboard can show the built-in offline fallback (3 findings dated
2024) even while the backend is up and every request returns 200, with the header still
reading "Backend connected". A reload shows the real data. Reload once before demoing, and
confirm FIND-001 reads **2025**, not 2024 — that is how you know you are looking at the
database and not the fallback.
