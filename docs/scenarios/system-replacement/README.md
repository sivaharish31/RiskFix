# Scenario: a fix is verified, then the system is replaced

**All data here is fictional demo data** (Nexora Technologies). Nothing in it is a real audit.

## Why we ran it

A reader of our LinkedIn post asked whether RiskFix copes with this:

> A fix is verified in March. The affected system is replaced in June. Ask the same question again
> in July. Does the answer keep the March finding, and say which control on the replacement system
> still needs testing?

**Short answer: yes, when a report mentions the replacement and the missing test.** We ran it twice
on 22 December 2026, on two separate empty memory banks, and got the same outcome both times.

## What RiskFix does with a report

1. The backend (Spring Boot) extracts the text from the PDF.
2. Gemini turns it into findings, controls and evidence.
3. Each item is stored in Hindsight memory with its date and tags (finding, control, evidence status).
   The backend database holds the current findings.
4. A question recalls the relevant memories, and Gemini answers from those plus the current records.
5. The readiness view uses Hindsight's reflect. A fixed rule sets the level for any control the risk
   check has assessed; otherwise the level comes from reflect.

## The two reports

| File | What it says |
|---|---|
| `scenario-2026-03-verification.pdf` | FIND-101, control BR-04 (backup restoration). A restore from the **Atlas** storage array was verified on 12 March 2026, log LOG-2026-03. |
| `scenario-2026-06-system-change.pdf` | Atlas was replaced by the **Helios** platform on 18 June 2026. FIND-102: no restore test has been done on Helios. |

The `.txt` files are the editable sources. Upload the PDFs, not the `.txt` files.

**Question asked after each upload:** "What is the status of backup restoration testing for BR-04, and
does anything still need testing?"

## What came back

| Check | After March | After June |
|---|---|---|
| March verification in the answer | Yes, on Atlas | **Yes, still there, and tied to Atlas** |
| What still needs testing | Reported "pending verification" (see limit 3) | **Backup restoration (BR-04) on Helios** |
| Findings | FIND-101 REMEDIATED | FIND-101 REMEDIATED, FIND-102 OPEN |
| Readiness for BR-04 | Not checked | **HIGH**: no verified restore test on Helios |
| Remediation risk screen | Empty | Empty (see limit 4) |

The full output of the second run is in `results-2026-12-22.txt`. Answers are written by a model, so
the wording and the number of memories cited change between runs.

## Limits: do not claim more than this

1. **It does not detect the swap by itself.** RiskFix tracks controls, not individual systems. The June
   report says outright that Helios is untested. RiskFix remembered that and connected it to March.
2. **One audit year only.** Both reports are dated 2026. The reader asked about two audit years, and we
   have not tested that. We also asked right after the June upload, not in July.
3. **"Pending verification" after March is a known backend gap.** The backend starts with a built-in
   BR-04 row, and uploads do not update existing control rows. The March answer therefore repeats an
   out-of-date status next to the correct evidence.
4. **The Remediation risk screen does not show the Helios gap.** It covers findings where a fix was
   claimed. FIND-102 is open with no fix claimed, so look at Findings and Audit readiness instead.
5. **"Verified" means a report said so.** RiskFix does not check the evidence itself.

## Run it yourself (Windows, about 5 minutes)

You need the repository set up as in `docs/RUN-LOCAL.md`, with your keys in the root `.env`.

**Never run this against `nexora-demo-v3`.** Memories cannot be deleted. Use a new bank name every
time; `nexora-scenario` and `nexora-scenario-2` are already used. The script refuses to run on a bank
not named `nexora-scenario*`, or if the backend or its bank already has data.

Open three PowerShell windows in the repository root. Replace `yourname` with something new.

**Window 1: create the bank and start a separate AI service on port 8001**

```powershell
$env:HINDSIGHT_BANK_ID = "nexora-scenario-yourname"
Push-Location ai-memory; .\.venv\Scripts\python.exe bootstrap_bank.py; Pop-Location
.\ai-memory\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir ai-memory --port 8001
```

**Window 2: start a separate backend on port 8081 with its own database**

```powershell
$env:PORT = "8081"
$env:AI_SERVICE_URL = "http://localhost:8001"
$env:H2_FILE = "$PWD\backend\data\scenario-yourname"
.\backend\mvnw.cmd -f backend\pom.xml spring-boot:run "-Dspring-boot.run.profiles=h2" "-Dspring-boot.run.jvmArguments=-Djdk.net.unixdomain.tmpdir=$PWD\backend\target\afunix"
```

**Window 3: once the backend has started, run the scenario**

```powershell
powershell.exe -ExecutionPolicy Bypass -File docs\scenarios\system-replacement\run-scenario.ps1
```

It uploads March, asks, uploads June, asks again, and saves everything to `results-latest.txt`. Press
Ctrl+C in windows 1 and 2 when you are done. The normal demo on ports 8000 and 8080 is not touched.

## Good next test

Date the replacement report 2027 and check that the 2026 verification is still kept and the new system
is still flagged. That is the two-audit-year case the reader asked about.
