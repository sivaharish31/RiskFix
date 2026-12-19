# Social posts: Members 1, 2 and 4

Member 3's posts are in `social.md`. Each member posts from their own account, in their own words;
edit these into your own voice before posting. Publish order: **article first**, then LinkedIn (needs
the article URL).

Constraints, from the content guide as recorded in `social.md`: LinkedIn under 800 characters,
hashtags on the last line, the repo link in the **main post**, the article URL and the Hindsight
repo link in the **first comment**, tag **Code.in**. Replace `<REPO>` and `<ARTICLE_URL>`.
Before posting, run the scan in `CHECKLIST.md` (never paste that file).

---

## Member 1 - frontend

**LinkedIn post** (727 characters with the repo link expanded)

```
Anyone can say their agent "remembers". Almost nobody shows what it remembered.

I built the interface for an audit agent so memory is checkable, not claimed.

Every answer shows the exact memories it used, as chips. Click one: full text, date, type, source document.

A compare screen asks the same question twice, memory off and on, side by side. Same records, only the memory flag differs.

One bug taught me the most: the dashboard briefly showed built-in fallback data while the header said "connected". A compliance tool cannot afford a silent lie, so it now never shows anything that is not real.

Built on Hindsight. Demo data only.

<REPO>

#AIAgents #AgentMemory #Hindsight #React #AI
```

**First comment**

```
Full write-up: <ARTICLE_URL>

Hindsight, if you want to try it: https://github.com/vectorize-io/hindsight
```

Then tag **Code.in** in the post or a follow-up comment.

---

## Member 2 - backend

**LinkedIn post** (723 characters with the repo link expanded)

```
The best property of the backend behind our audit agent is what it does when things go wrong.

Three rules:

1. An older document never rolls a newer one back. Upload the 2025 remediation report after the 2026 audit and nothing drops back to "open".

2. "The document did not say" is a valid value. A remediation report has no severity, so a null keeps what the audit set.

3. An outage never looks like good news. Endpoints return an empty answer with a null marker, so the UI can't mistake it for "all clear".

The database holds current verified state; Hindsight holds the agent's memory. Kept apart on purpose.

Demo data only.

<REPO>

#AIAgents #AgentMemory #Hindsight #SpringBoot #AI
```

**First comment**

```
Full write-up: <ARTICLE_URL>

Hindsight, if you want to try it: https://github.com/vectorize-io/hindsight
```

Then tag **Code.in** in the post or a follow-up comment.

---

## Member 4 - demo and release

**LinkedIn post** (739 characters with the repo link expanded)

```
A demo that only works if you click in the right order is not a demo.

Our audit agent must see 2024, then 2025, then 2026, and get smarter at each step. One wrong order and the story collapses.

So I wrote one command: reset the database, seed three documents in the one order that works, print the findings after each upload and assert what must be true. It retries twice, then fails loudly.

Why retries: extraction is a model call. One upload returned zero findings; the same file returned three on retry.

What reset can't do: the memory bank is cumulative and can't be rewound. Writing that down mattered more than the script.

Demo data only.

<REPO>

#AIAgents #AgentMemory #Hindsight #DevTools #AI
```

**First comment**

```
Full write-up: <ARTICLE_URL>

Hindsight, if you want to try it: https://github.com/vectorize-io/hindsight
```

Then tag **Code.in** in the post or a follow-up comment.
