# My Hindsight agent remembered every finding, but not when

The agent could recall every audit finding we had ever given it. Ask it about privileged
access and it would quote the exact wording from a 2024 report. Then I asked it which
controls had failed *more than once*, and it had nothing — not a wrong answer, an empty
one. The memories were all there. They just all claimed to have happened that afternoon.

That bug cost me an hour and changed how I think about agent memory. Recall is the easy
half. Giving a memory a position in time is what turns a pile of recalled text into
something an agent can reason over.

## What the system does

RiskFix is a compliance and audit agent. You hand it audit reports, remediation logs and
policy documents; it reads them, remembers what it found, and answers questions about the
organisation's compliance posture using everything it has seen before.

The part that makes it useful is not the chat box. It is that the agent's answer to
"did we have problems with access control?" is different in year three than it was in
year one, because it is reasoning over three years of accumulated findings rather than
over whichever document you happened to upload last.

It hangs together in three pieces:

- **A React dashboard** for documents, findings, controls, chat and a memory view.
- **A Spring Boot service** on MySQL that owns documents, extracted findings, controls
  and evidence — the structured, current, verified state of the world.
- **A Python memory service** that talks to [Hindsight, the agent memory system built by
  Vectorize](https://github.com/vectorize-io/hindsight), and to Gemini for extraction and
  answer synthesis.

That third service exists as a separate process for an unglamorous reason: Hindsight ships
SDKs for Python, TypeScript and Go, and the rest of our stack is Java. Rather than
hand-roll a Java client against the REST API and own that maintenance forever, I put the
memory layer behind an HTTP boundary and let each side use the tools it actually has. It
turned out to be the best architectural accident of the project — the Java service and the
memory service share no source files at all, so they can be developed and deployed
independently.

The split that matters most is the one between MySQL and Hindsight. MySQL holds what is
*currently true and verified*. Hindsight holds what the organisation has *experienced over
time*. A compliance agent that conflates those two will confidently tell you a control is
fine because somebody once wrote down that they fixed it.

Everything in this post runs on demo data: a fictional company, Nexora Technologies, and
three fictional documents (a 2024 audit, a 2025 remediation report and a 2026 audit). The demo
ran locally on an embedded H2 database; MySQL is the default datasource and was verified
separately. Nothing here is real audit evidence.

## The part that broke: memory without time

Here is the pipeline. A document comes in, Gemini extracts structured findings, controls
and evidence, the backend validates and persists them, and then each item is written into
Hindsight as a self-contained sentence with tags.

The tags are not decoration. In Hindsight they scope what recall can see, so the tag
scheme is effectively the query interface:

```python
def build_tags(*, finding_code=None, control_code=None, audit_year=None, kind=None):
    """`kind` is our own classification: finding | remediation | evidence | policy.
    It is ours, not Hindsight's — Hindsight derives its own fact type."""
    tags = [settings.demo_tag]
    if finding_code:  tags.append(f"finding:{finding_code}")
    if control_code:  tags.append(f"control:{control_code}")
    if audit_year:    tags.append(f"year:{audit_year}")
    if kind:          tags.append(f"kind:{kind}")
    return tags
```

This worked immediately. Retain, then recall, and the agent could pull the right finding
for the right control. I was pleased with myself for about twenty minutes.

Then I asked it to find controls that had failed in more than one audit cycle, and got
nothing back. Not an error — an empty list. I went looking at the bank and every memory,
including ones extracted from a 2024 report, carried the same creation date: today.

Of course they did. I had never told Hindsight *when* any of this happened. It had
faithfully recorded the moment I called `retain`, which is the correct default and exactly
the wrong thing for a corpus of historical documents. Every year of audit history had
collapsed into a single instant.

The fix is one keyword argument, and the comment I left on it is the thing I would most
want to tell past me:

```python
if timestamp is not None:
    # Without this Hindsight stamps the memory with today's date, which makes
    # every 2024 finding look like it happened during the demo. Audit year is
    # the whole point of recurring-finding detection.
    kwargs["timestamp"] = timestamp
```

Upstream of that, each finding is stamped at the close of its own audit year rather than
at ingestion time:

```python
def _audit_period_end(audit_year: int | None) -> datetime | None:
    """Timestamp a finding at the close of its audit year."""
    if not audit_year or audit_year < 1990 or audit_year > 2100:
        return None
    return datetime(audit_year, 12, 31, tzinfo=timezone.utc)
```

Re-ingest, and the bank goes from one undifferentiated blob to memories distributed across
2024, 2025 and 2026 — some carrying exact dates lifted from the documents themselves.
Temporal recall starts working. Cross-year reasoning becomes possible. One argument.

## Recurrence is not repetition

With time in place I could finally look for controls that keep failing. My first rule was
the obvious one: a control is recurring if it has findings in two or more distinct audit
years.

That flagged everything. The reason is boring and important — a remediation report
*restates last year's finding code* while describing the fix. So a control that failed once
and was then properly remediated looks, to a naive year-counting rule, exactly like a
control that failed twice.

The rule that actually works needs a second condition:

```python
def detect_recurring_findings(min_years: int = 2) -> RecurringResponse:
    """Find controls that failed again, not controls being tracked.

    Two conditions, both required:
      * findings in `min_years` or more distinct audit years, AND
      * two or more distinct finding codes.

    A genuinely recurring control has a NEW identifier raised against it in a later
    cycle — BR-04 failing as FIND-002 in 2024 and again as FIND-007 in 2026 is a
    pattern; FIND-001 being followed up in 2025 is not.
    """
```

Across three audit cycles the system now surfaces three genuinely recurring controls, with
severity trajectories read out of the memory text: data retention drifting MEDIUM → HIGH,
backup restoration escalating HIGH → CRITICAL, and privileged access actually improving,
HIGH → LOW. That last one matters as much as the failures. An agent that only reports
deterioration is a smoke alarm, not an analyst.

## Keeping remembered history apart from verified fact

The other thing I would not design differently: the answer prompt keeps two context blocks
physically separate, and says so out loud.

```python
--- REMEMBERED HISTORY (recalled from previous audits) ---
{memories}
--- CURRENT VERIFIED STATE (from the compliance database) ---
{records}
```

With rules that forbid blurring them: distinguish a historical finding from a remediation
that was *recorded* as done from evidence that has been *independently verified*; if a
remediation is recorded but its evidence is unverified, say so explicitly; never invent a
finding, date or citation.

Ask the finished system whether there were past access-control problems and it answers
from both halves at once — that the 2024 finding exists, that it is remediated, that the
control's evidence is verified, *and* that a later related finding is still open. The last
clause is the one that only exists because of memory: that finding is not in the records
block at all. It came back from recall.

## Claimed is not verified

The most useful thing the memory made visible is a gap that no single document shows.

In the 2025 remediation report, the backup restoration finding (FIND-002) reads as progress:
the testing procedure was rewritten and approved in March 2025. But the same report says the
first restoration test under that procedure had never been evidenced to internal audit, and the
test log was never provided. The remediation was *claimed*. It was never *verified*. In 2026
the same control failed again as a new finding, FIND-007, and its severity was raised from HIGH
to CRITICAL because it was a repeat.

Read in isolation, the 2025 report is reassuring. Read alongside the other two, it is a
warning that arrived a year early. So the remediation-risk screen scores exactly that
situation: a finding that carries a remediation, whose supporting evidence is missing or
pending, or whose last verification has gone stale.

The score is not asked of a model. It is computed from the retained memories and the evidence
state by a fixed table, and the one-sentence reason shown beside each score is assembled from
those same facts with no model call, so there is nothing to invent. A compliance tool that
publishes a prediction because a model was told to make one is a liability. The same rule
sets a floor under the readiness briefing: the briefing is written with Hindsight's `reflect`,
and `reflect` can rate a control worse than the deterministic score but never better, because it
is not stable from one run to the next.

## Memory on, memory off

Claims about memory are easy to make and hard to see, so the product shows it. The compare
screen asks the same question twice: once with recall, once without. The backend calls the AI
service twice with the same question and the same current records, and only the memory flag
differs, so the comparison cannot be unfair by accident. The memory-off side answers from the
current records alone, under the same prompt rules. What changes on screen is the memory
itself: no recalled memories on one side, and on the other the cited memories rendered as
chips, each one opening its full text, date, type and source document. Showing the exact
memories an answer used is what turns "the agent remembers" from a claim into something an
auditor can check.

## How Hindsight is used

Four operations carry the product, and each earns its place:

- **retain** writes every finding, remediation action and evidence observation as its own
  memory, scoped by tags and stamped with the date it actually happened.
- **recall** answers questions, scoped by those tags, then deduplicated.
- **reflect** synthesises across the whole bank for the audit-readiness briefing, with each
  claim traceable to the memories it is based on.
- **mental model** keeps a self-updating narrative of the organisation's compliance posture.
  Left alone, it separated claimed remediation from verified remediation without being told to.

The bank is also configured for the job: skeptical and literal, because a remediation *recorded
as done* is not evidence that it was *independently verified*. The full breakdown, with the tags
and the measured numbers, is in the
[README](https://github.com/sivaharish31/RiskFix#how-hindsight-memory-is-used).

## What I would tell someone starting this

**Pass a timestamp on every retain.** If your memories describe things that happened
before now, the ingestion time is not the event time, and nothing temporal will work until
you separate them. This is the single highest-leverage line in the codebase.

**Deduplicate before you render.** Hindsight often stores one fact more than once — as a
world fact and as an observation — and appends structured context to the text. Sixteen
retained items became sixty-two memories, and a single recall came back with seventy-three
results. The model copes fine with breadth; a human staring at a memory panel does not. I
show the top eight deduplicated and pass up to forty to the model.

**Design your tags as a query language**, because that is what they are. Tags scope
visibility on recall, so `control:BR-04` and `year:2026` are not metadata — they are the
only reason cross-year analysis is a lookup instead of a full scan. More on the general
shape of this in [Vectorize's primer on agent memory](https://vectorize.io/what-is-agent-memory)
and the [Hindsight documentation](https://hindsight.vectorize.io/).

**Let the memory layer be its own service.** Mine runs as a Python process behind HTTP
because the SDK I wanted was not available in the language the rest of the stack uses.
That constraint produced a cleaner boundary than I would have drawn on purpose.

**Recurrence needs an identity rule, not just a count.** Two occurrences of the same
identifier is a follow-up. Two different identifiers against the same control is a pattern.
Getting that distinction wrong produces an agent that cries wolf about every item it is
tracking.

The memory was never the hard part. Hindsight made retain and recall close to trivial.
The hard part was everything I had to decide *about* those memories: when they happened,
which ones are the same fact wearing two hats, and which ones the agent is allowed to
present as verified truth rather than as something it merely remembers.
