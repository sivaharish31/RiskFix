# A remediation nobody verified: teaching a Hindsight agent to doubt its own history

A compliance team closes a finding. The ticket says "remediated", the policy is updated,
the quarter ends. Two audits later the same control fails again, and nobody is surprised
in hindsight, because the evidence that the fix worked was never collected.

That gap is invisible in any single document. The 2025 remediation log says the backup
restoration procedure was updated. It does not say the restore was ever tested. The 2026
audit raises the same control as a brand new finding. You only see the pattern if you hold
all three years at once, which is exactly what people do not do, and exactly what an agent
with persistent memory can.

This is the second half of the story of RiskFix, a compliance and audit agent built on
[Hindsight](https://github.com/vectorize-io/hindsight). The first part was about giving
memories a position in time. This part is about what you can build once they have one:
flagging a risk *before* it recurs, writing an audit-readiness briefing the agent can
defend, and proving, with a number, that the memory is doing the work.

Everything below was measured against a live Hindsight Cloud bank holding three years of
fictional audit history for an invented company, Nexora Technologies. All demo records are
labelled as demo data.

## The claim worth making

A chatbot over documents can answer "what did the 2024 audit say about backups?" Anyone
can. The product claim here is different:

> The agent can tell you which remediations you should not trust yet, and say why, using
> history no single document contains.

For that claim to be credible three things have to be true. The agent must separate what
was *claimed*, what was *recorded as done* and what was *independently verified*. The
verdict must not be something a model improvised. And you must be able to switch the
memory off and watch the answer get worse.

## Scoring distrust without asking a model

My first instinct was to hand the recalled memories to Gemini and ask which remediations
look shaky. I threw that away within a day, for a reason that only shows up in real data:
the memories for one finding describe every moment of its life. FIND-002 produces sixteen
memories, and its text contains "IN PROGRESS", "VERIFIED", "OPEN" and "MISSING" all at
once. Asking a model to pick the current status out of that is asking it to guess, and a
compliance tool that guesses is worse than no tool.

So the verdict is structural. Scope comes from tags: a finding is only a candidate if a
remediation cycle demonstrably happened, meaning it has `kind:remediation` memories or it
appeared in two or more audit years. Evidence state is read only from the memories that
state it as an enum value (`kind:policy` and `kind:evidence`). Then a fixed table decides:

```python
# The scoring table. Nothing below is inferred by a model.
if status is None:
    level = RiskLevel.HIGH
elif status in _UNSUPPORTED:          # MISSING, PENDING_VERIFICATION, OUTDATED
    level = RiskLevel.HIGH
elif months is not None and months > stale_after_months:
    level = RiskLevel.MEDIUM          # verified, but longer ago than 12 months
elif recurred_as:
    level = RiskLevel.MEDIUM          # verified, yet the control failed again
else:
    level = RiskLevel.LOW
```

The explanation sentence is assembled from those same facts, so there is nothing to
hallucinate and the endpoint returns fast enough for a dashboard. On the demo bank it
reports backup restoration (BR-04) and data retention (DR-02) as HIGH, because their
remediation was recorded but the evidence was never verified, and privileged access
(AC-01) as MEDIUM: verified, but 14 months ago, and the control then failed again as
FIND-009. That last row is the interesting one. A "verified" label that is fourteen
months old and has since been contradicted is not worth much, and the table says so.

## Reflect: a briefing the agent can cite

For the readiness briefing I used Hindsight's `reflect`, which synthesises across the whole
bank instead of retrieving from it, and returns the memories it drew on. That provenance
is the whole point: every claim in the briefing can link back to a source.

Then the measurement that changed the design. Once a mental model exists in a bank,
`reflect` prefers to answer from it and cites nothing else:

| `exclude_mental_models` | memories cited | controls covered | time | tokens |
|---|---|---|---|---|
| false | 0 | 2 | 5.0 s | 19.7k |
| true | 133 | 3 | 10.4 s | 79.3k |

The cheaper call is the worse one. It leaves the provenance list empty, which breaks the
promise the feature makes, and it silently drops a control. So I exclude the mental model
on purpose, pay four times the tokens, and cache the briefing for ten minutes. A cold load
takes about fifteen seconds; a cached one is instant.

Two more decisions came out of reading the output rather than the docs. After the call, any
control that the risk or recurrence analysis knows about but `reflect` omitted is added
deterministically, so a briefing never quietly forgets a control it has evidence for. And
the *predicted recurrence* flag is not asked of the model at all. It is derived from the
recurrence detection and the control's current evidence state. A prediction a model was
merely told to make is exactly what a compliance tool must not publish.

## A mental model, and a timeline we had to build ourselves

Hindsight can also synthesise a mental model: a narrative of the whole bank that it
rebuilds on demand. The first one it wrote derived the claimed-versus-verified distinction,
and the HIGH to CRITICAL escalation of the backup finding, without being prompted to.

We wanted to show that narrative changing as documents arrive. The history endpoint returns
an empty list on our plan; I confirmed it by refreshing twice and watching the content
change from 3,784 to 2,882 characters while history stayed empty. So the service keeps its
own snapshot after each document.

That timeline needs an honest caption. A snapshot is not "what the agent knew after this
document". A bank is cumulative and cannot be rewound, so a snapshot taken after the 2024
audit on a bank that already holds 2025 and 2026 describes all three. It shows the
narrative at the moment each upload finished. I would rather label it that way than
present a convenient fiction.

## Proving the memory matters

The test I trust most is the dullest: ask the same question twice, once with memory and once
without, over the same structured records. The backend exposes both runs side by side.

Question: *"Did we have any previous problems with access control, and are they resolved?"*

With memory the agent recalls eight memories, names FIND-001, states the remediation,
notes that the evidence was verified, and then adds the part no document contains: the
control failed again in 2026. With memory switched off it recalls none, and can only
restate whatever the current records say.

I also scored six facts a correct answer must contain, by hand, on a fresh bank built only
from the three uploaded documents. With memory: five or six of six depending on the
question. Without: zero. That is a small test, and I would not publish it as a benchmark.
It is, however, the visible before-and-after the product needs, and it is reproducible
from the repository.

## What broke, and why it is the useful part

**Concurrent requests crashed a healthy bank.** The Hindsight client is asynchronous
underneath and binds its HTTP session to the first event loop that touches it. FastAPI runs
requests on a thread pool, so the second concurrent request failed with a timeout-context
error even though Hindsight was fine. The fix was a thin proxy that owns one event loop on
one thread and routes every call through it. After that, twenty-four concurrent requests all
returned 200.

**An outage looked like good news.** When Hindsight was unreachable the risk endpoint
returned an empty list, which a dashboard renders as "nothing is at risk". A compliance
tool must never say that by accident. An unreadable bank now returns a 503, and the backend
turns an unreachable AI service into an explicit marker that the interface can tell apart
from a genuine empty result.

**My own fix introduced a regression.** To make status parsing robust I made the worst case
win and matched on substrings. Then the prose "the test log is missing" in one memory
matched, and recurring detection reported a control as MISSING while the risk module said
PENDING_VERIFICATION. It passed my tests because I only tested one bank. Both modules now
share one resolver, and I check free-text parsing on more than one data set.

**Retaining twice is not retaining once.** The same `document_id` replaces a memory, even
when its content changed. A different id with identical content stores a duplicate. Keys
are now built from the filename, so re-uploading a report replaces its own memories rather
than doubling them. Hindsight cannot delete memories, so the first bank I built carries
about sixty duplicates from before this was understood. I built a clean second bank from a
seed script instead of pretending the first one was tidy; it holds 106 memories against 149
and answered the recurring-pattern question six facts out of six rather than five.

## What I would tell someone building this

**Keep verdicts out of the model.** Use recall and `reflect` for evidence and narrative.
Use a table you can read for anything a person will act on.

**Treat provenance as a feature, then spend what it costs.** The cheaper `reflect` call
was faster and uncited. Decide which of those you can ship.

**Make failure loud.** In a domain where "no findings" is a meaningful answer, an empty
list from a failed dependency is a lie. Separate "nothing" from "could not look".

**Test a memory system the way users will break it.** Upload documents out of order. Stop
the memory service mid-demo. Run twenty-four requests at once. Every serious defect I found
came from there, none from the happy path.

**Be exact about what your visualisation shows.** A timeline of snapshots is not a replay
of what the agent knew. Say so on the screen.

The memory was never the difficult part. Retain and recall are close to trivial. The work
was deciding what the agent is allowed to *conclude* from what it remembers, and making it
say, plainly, which parts it merely remembers and which parts anyone has checked.

The code is public: [github.com/sivaharish31/RiskFix](https://github.com/sivaharish31/RiskFix).
The Hindsight notes in `docs/HINDSIGHT-NOTES.md` record each behaviour above as I measured
it, including the ones the documentation did not mention.
