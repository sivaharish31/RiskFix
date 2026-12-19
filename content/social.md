# Social posts — Member 3 (AI & Memory)

Publish order: **article first**, then LinkedIn (needs the article URL), then Reddit.

---

## LinkedIn post

> Paste as-is. Under 800 characters, as the guide's prompt asks. Hashtags must stay on the last line.
> Replace `<REPO>` — the repo link has to be in the main post body, not a comment.

```
Most "agent memory" demos are just a longer context window.

The test is reasoning across time. Mine failed: every memory I stored claimed to have happened today.

Three things I'd change:

1. Pass a timestamp on every retain. Ingestion time is not event time. Without it, three years of audit history collapsed into one instant.

2. Treat tags as a query language. In Hindsight they scope what recall sees, so control:BR-04 + year:2026 is a lookup, not a scan.

3. Deduplicate before rendering. 16 stored items became 62 memories; one recall returned 73.

Before: "no audit history available."
After: recalls the 2024 finding, confirms the fix, flags a 2026 one open.

Hindsight made recall trivial. Deciding what the memories meant was the work.

<REPO>

#AIAgents #AgentMemory #Hindsight #LLM #AI
```

**First comment** (the guide asks for the article URL *and* the Hindsight repo — put both):

```
Full write-up: <ARTICLE_URL>

And here's Hindsight if you want to try it: https://github.com/vectorize-io/hindsight
```

Then tag **Code.in** in the post or a follow-up comment.

---

## Reddit — link post

Submit as a **Link** post (not a self post) to one of:
`r/llmdevs` · `r/sideproject` · `r/aiagents` · `r/aimemory`

`r/aimemory` is the most on-topic; `r/llmdevs` has the most traffic.

**Title options** — pick one, keep it declarative, no emoji, no "Show HN"-style prefix:

```
My agent remembered every audit finding, but not when any of them happened
Giving agent memories a timestamp was the one line that made cross-year reasoning work
I built an audit agent on Hindsight — the hard part wasn't recall, it was time
Recurrence needs an identity rule, not a date count: what I learned building agent memory
```

**First comment** (most of these subs expect the author to add context):

```
Author here. The short version: I'm storing audit findings in Hindsight and asking the
agent to spot controls that fail repeatedly across audit cycles.

Recall worked on day one. Cross-year analysis returned nothing — every memory carried
today's date, because I never passed a timestamp on retain. One keyword argument fixed it.

The second surprise: "same control, two different years" flags everything, because a
remediation report restates last year's finding code. A real recurrence needs a NEW
finding code against the same control.

Code and the full reasoning are in the post. Happy to answer questions.
```

---

## Checklist before posting

- [ ] None of the banned words from the content rules (see issue #15), anywhere — title, body, hashtags, image alt text, screenshot filenames
- [ ] No event-style or education-themed hashtags (see issue #15)
- [ ] Article is public and linkable (not Google Drive)
- [ ] Repo link present in the LinkedIn **main post**
- [ ] Hindsight repo link in the **first comment**
- [ ] Code.in tagged
- [ ] Reddit submitted as a **Link** post
