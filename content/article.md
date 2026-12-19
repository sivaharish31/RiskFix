# I Built an AI Compliance Agent That Remembers Last Year's Audit

Ask an assistant whether last year's access-control problems were fixed and it will answer fluently about whatever you pasted into the window. It has no idea there was a last year. In compliance that is the failure that matters, because the dangerous question is never "what does this report say?" but "have we been here before?"

We built [RiskFix](https://github.com/sivaharish31/RiskFix) to answer the second question, with memory in [Hindsight](https://github.com/vectorize-io/hindsight) rather than in a prompt. Our first version failed more quietly than forgetting. The agent could recall every finding we had ever given it, but not when it happened: every 2024 memory claimed to have happened that afternoon. Fixing that took one argument, and it changed how we think about agent memory.

Everything below was checked against the repository, and limitations are stated plainly. The data is synthetic: a fictional company, Nexora Technologies, and five invented documents covering 2024 to 2027, each headed "DEMO DATA - FICTIONAL ORGANISATION". There are no customers and no real audits.

## The problem

Audit findings repeat, and the most important fact usually sits in the gap between documents. A remediation report says a backup-testing procedure was rewritten and a test was run, but no one has seen the test log. Our demo stages the aftermath: backup restoration (control BR-04) is raised as FIND-002 in 2024, recorded in 2025 as in progress with its evidence pending verification, and fails again as FIND-007 in 2026. A 2027 retest then verifies it.

## Architecture

Three services. A React and TypeScript frontend. A Spring Boot (Java 21) backend that owns documents, findings, controls and evidence. A Python FastAPI service that does all the Gemini and Hindsight work. The browser talks only to the backend, so no API key reaches the frontend. Gemini (`gemini-2.5-flash` by default) extracts and writes; [Hindsight](https://hindsight.vectorize.io/) remembers.

![RiskFix system architecture showing React, Spring Boot, Python FastAPI AI service, Gemini 2.5 Flash, and Hindsight Cloud](riskfix-architecture.png)

The memory layer is a separate process because Hindsight documents Python, TypeScript and Go clients but no Java one, and we preferred the official SDK to a hand-rolled REST client.

The relational store is deliberately not the memory. It holds current state; Hindsight holds history. MySQL is the default datasource and its schema migration and startup validation were verified against MySQL 8.4. The demo itself ran on a file-backed H2 profile.

Spring Boot communicates with the Python AI and memory service over typed HTTP calls in `backend/src/main/java/com/riskfix/client/AiMemoryClient.java`:

```java
    public Optional<AiRetainResponse> retain(AiRetainRequest request) {
        try {
            AiRetainResponse response = aiRestClient.post()
                    .uri("/retain")
                    .contentType(MediaType.APPLICATION_JSON)
                    .body(request)
                    .retrieve()
                    .body(AiRetainResponse.class);
            return Optional.ofNullable(response);
        } catch (Exception e) {
            log.warn("AI service /retain call failed: {}", e.getMessage());
            return Optional.empty();
        }
    }

    public Optional<AiAnswerResponse> answer(AiAnswerRequest request) {
        try {
            AiAnswerResponse response = aiRestClient.post()
                    .uri("/answer")
                    .contentType(MediaType.APPLICATION_JSON)
                    .body(request)
                    .retrieve()
                    .body(AiAnswerResponse.class);
            return Optional.ofNullable(response);
        } catch (Exception e) {
            log.warn("AI service /answer call failed: {}", e.getMessage());
            return Optional.empty();
        }
    }
```

## Ingestion

A PDF or DOCX upload is parsed by PDFBox or Apache POI; other types are rejected. The backend calls the AI service's `/extract`, where Gemini is told to return JSON containing only what the document states, with null for anything it does not. Each item is validated individually and malformed ones are dropped. Text under 200 characters is refused (usually a scanned image; we do not do OCR).

The backend validates again, upserts findings by code (an older document never rolls back a newer status), and calls `/retain`. If the AI service is down at extraction, the upload still returns, marked `UPLOADED` with zero findings.

## Retaining, and the bug that was about time

This is from `ai-memory/app/ingestion.py`:

```python
    for finding in request.findings:
        memory_id = retain_memory(
            content=_finding_sentence(finding),
            tags=build_tags(
                finding_code=finding.code,
                control_code=finding.controlCode,
                audit_year=finding.auditYear,
                kind="remediation" if finding.status and finding.status.value in {"REMEDIATED", "VERIFIED"} else "finding",
            ),
            metadata={
                "severity": finding.severity.value if finding.severity else "",
                "status": finding.status.value if finding.status else "",
                "auditYear": str(finding.auditYear or ""),
                "sourceFilename": request.filename,
                "backendDocumentId": str(request.documentId),
                "findingCode": finding.code,
            },
            document_id=f"{doc_ref}:finding:{finding.code}",
            context=f"Audit finding extracted from {request.filename}",
            timestamp=_audit_period_end(finding.auditYear),
        )
```

Each finding becomes one self-contained sentence ("In the 2024 Nexora Technologies audit, FIND-002 found: ..."), and the tags carry the structure. Tags are not decoration: in Hindsight they scope what recall can see, so the tag scheme is effectively the query interface. Three decisions cost us real time:

- **Timestamp.** Without it Hindsight stamps today's date, the right default and exactly wrong for historical documents. Every year of history collapsed into one instant, and asking which controls had failed more than once returned an empty list. We now stamp each finding at the end of its audit year.
- **`document_id` is the filename, not the backend's upload id.** Hindsight upserts on `document_id`. Keyed on the upload id, the same file stored twice, and a code comment records the bank growing from 133 to 151 memories over one afternoon of re-seeds.
- **Status goes in a tag.** Hindsight rewrites retained text into its own facts and can drop a word like "verified", but it copies tags onto every fact it derives.

## Recalling

Under the hood, `recall_memories()` in `ai-memory/app/memory.py` scopes every retrieval by tags and deduplicates near-identical facts before returning them:

```python
def recall_memories(
    *,
    query: str,
    tags: list[str] | None = None,
    tags_match: str = "any",
    types: list[str] | None = None,
    budget: str = "mid",
    max_tokens: int = 4096,
) -> list[MemoryItem]:
    client = get_client()
    if client is None:
        return []

    kwargs: dict[str, Any] = {
        "bank_id": settings.hindsight_bank_id,
        "query": query,
        "budget": budget,
        "max_tokens": max_tokens,
    }
    if tags:
        kwargs["tags"] = tags
        kwargs["tags_match"] = tags_match
    if types:
        kwargs["types"] = types

    try:
        response = client.recall(**kwargs)
    except Exception as exc:  # noqa: BLE001
        log.error(
            "Hindsight recall failed for query=%r: %s", query[:80], describe_api_error(exc)
        )
        return []

    results = getattr(response, "results", None) or []
    items = [_recall_result_to_item(result) for result in results]
    found = [item for item in items if item.text]
    return dedupe_memories(found)
```

From `ai-memory/app/answering.py`:

```python
    if request.useMemory:
        # Scope the recall to our demo tag so unrelated banks cannot bleed in.
        memories = recall_memories(
            query=request.question,
            tags=[settings.demo_tag],
            tags_match="any",
            budget="mid",
        )
    else:
        # Not an empty recall -- no recall at all. Nothing is sent to Hindsight,
        # which is what makes this an honest "before" rather than a filtered view.
        memories = []
        log.info("useMemory=false; skipping recall for: %.60s", request.question)
```

The prompt keeps three blocks apart: remembered history, the current verified state from the database, and the question. Gemini must distinguish a historical finding, a remediation recorded as done, and evidence independently verified as current, and use only facts in the blocks. `usedMemory` is true only if something was actually recalled.

## With and without memory

`/api/chat/compare` in `backend/src/main/java/com/riskfix/controller/ChatController.java` asks the same question twice, once with memory and once without; the second call does no recall at all:

```java
    @PostMapping("/chat/compare")
    public ChatCompareResponseDto compare(@RequestBody @Valid ChatRequest request) {
        List<FindingDto> findings = findingService.getAllFindings();
        List<ControlDto> controls = controlService.getAllControls();
        AiAnswerRecords records = new AiAnswerRecords(findings, controls);

        long start1 = System.currentTimeMillis();
        Optional<AiAnswerResponse> withMemOpt = aiMemoryClient.answer(
                new AiAnswerRequest(request.question(), records, true));
        long latency1 = System.currentTimeMillis() - start1;
        if (withMemOpt.isEmpty()) {
            throw new AiServiceException("AI service unavailable for comparison", null);
        }

        long start2 = System.currentTimeMillis();
        Optional<AiAnswerResponse> noMemOpt = aiMemoryClient.answer(
                new AiAnswerRequest(request.question(), records, false));
        long latency2 = System.currentTimeMillis() - start2;
        if (noMemOpt.isEmpty()) {
            throw new AiServiceException("AI service unavailable for comparison", null);
        }

        return new ChatCompareResponseDto(
                request.question(),
                toResponseDto(withMemOpt.get(), latency1),
                toResponseDto(noMemOpt.get(), latency2));
    }
```

Both are real Gemini calls, and the no-memory prompt is not weakened, because a comparison against a deliberately bad baseline proves nothing. Without memory, current records still name FIND-001 and FIND-009, but miss the 2024 problem and the 2025 independent verification. With Hindsight, eight recalled memories answer the plain-English question across years with no hand-written joins. We have not benchmarked answer quality; it is a side-by-side a reader can evaluate for themselves.

![Side-by-side comparison answering the same access-control question with Memory OFF (0 memories used) versus Memory ON (8 memories used)](screenshots/07-compare-responses.png)

## Source traceability

An answer returns the memories it used (the prompt sees up to 40 by default, the UI shows 8) and source chips built only from finding and control codes present in the tags of recalled memories, so a chip always points at something retrieved. The limit: we instruct Gemini to cite codes but nothing verifies the prose, so chips show what was retrieved, not proof that a sentence used it.

![AI Assistant answer showing 8 retrieved historical audit memories rendered as clickable source chips](screenshots/06-assistant-memory-answer.png)

## Rules, not model guesses

Recurrence detection is deterministic: a control needs findings in at least two distinct audit years and at least two distinct finding codes. The second condition exists because a remediation report restates the same code, so years alone would flag every tracked finding.

On our demo bank, built from the 2024, 2025 and 2026 documents, three controls recur. Data retention drifts from MEDIUM to HIGH, backup restoration escalates from HIGH to CRITICAL, and privileged access improves from HIGH to LOW. That last one matters as much as the failures: an agent that only reports deterioration is a smoke alarm, not an analyst.

Remediation risk uses no model at all. From `ai-memory/app/risk.py`:

```python
        # The scoring table. Nothing below is inferred by a model.
        if status is None:
            level = RiskLevel.HIGH
        elif status in _UNSUPPORTED:
            level = RiskLevel.HIGH
        elif months is not None and months > stale_after_months:
            level = RiskLevel.MEDIUM
        elif recurred_as:
            level = RiskLevel.MEDIUM
        else:
            # Verified, current, and the control has not failed again. Nothing
            # to distrust, so it is not listed at all.
            continue
```

On that bank it rates backup restoration and data retention HIGH, because remediation was recorded but the evidence was never verified, and privileged access MEDIUM: verified 14 months ago, then failed again as FIND-009. Evidence state per control resolves by latest audit year, worst case within a year, so a later verified retest can clear an earlier "missing".

## What went wrong

**An outage read as "nothing at risk".** Our first version turned a Hindsight failure into an empty list. In `ai-memory/app/patterns.py` it now raises instead:

```python
    except Exception:  # noqa: BLE001
        log.exception("list_memories failed for tag %s", tag)
        raise MemoryUnavailableError(f"Hindsight list_memories failed for {tag}") from None
```

The service maps that to a 503.

**A threading bug that serial tests cannot see.** The Hindsight Python client is async underneath, and calls from different worker threads failed with "Timeout context manager should be used inside a task". We now run every call on one dedicated event-loop thread, and 24 concurrent requests against the live bank all returned the same result.

**Silent forgetting.** If every retain fails, the upload still returns 200. We now log an explicit "MEMORY LOSS" error.

## Limitations

- Synthetic data only. No real deployment, no authentication, and we make no production-readiness claim.
- Hindsight cannot delete memories and the bank is cumulative, so resets need care.
- The backend keeps the first row it sees for a control code. Later documents change the memory, not that row.
- Extraction is an LLM: we validate shape, not truth.
- If recall fails during chat, the answer silently degrades to database-only, flagged only by `usedMemory: false`.
- Retain and recall were exercised against live Hindsight, not in automated CI.

The second part covers evidence decay and the audit-readiness briefing built with Hindsight's `reflect`. For background, see Vectorize's [overview of agent memory](https://vectorize.io/what-is-agent-memory).

## Links

- **RiskFix GitHub:** [https://github.com/sivaharish31/RiskFix](https://github.com/sivaharish31/RiskFix)
- **Hindsight GitHub:** [https://github.com/vectorize-io/hindsight](https://github.com/vectorize-io/hindsight)
- **Hindsight Documentation:** [https://hindsight.vectorize.io/](https://hindsight.vectorize.io/)
- **Vectorize Agent Memory:** [https://vectorize.io/what-is-agent-memory](https://vectorize.io/what-is-agent-memory)
