# Team video: script and shot list

Target length about 2:10. Record **after** all five features are visible through `/api/*`, from a
seeded run (`scripts\demo-reset.ps1 -Clean` ending in `SEEDED AND VERIFIED`) and the pre-flight in
`DEMO-SCRIPT.md`. Check the content guide for a length or format requirement before recording;
none is recorded in the repository.

Everything spoken ends up as auto-generated captions, so the spoken words are held to the same
rules as the written ones. Run the scan in `CHECKLIST.md` on this file, then read the captions in
full before the video goes public.

## Shot list

| time | section | on screen | narration |
|---|---|---|---|
| 0:00-0:20 | Problem | Title card, then the Remediation risk screen for FIND-002 | "A compliance finding gets marked remediated. Nobody verifies it. Two years later the same control fails again, and nobody saw the pattern, because every audit started from a blank page. Everything you will see is demo data: a fictional company." |
| 0:20-1:20 | The demo | The 60-second run from `DEMO-SCRIPT.md`, uncut: Overview, AI assistant, Compare responses, Remediation risk, Audit readiness | Follow beats 1 to 5. Let the Compare screen make the argument: memory off on one side, memory on the other, same question. Pause two seconds on each screen before speaking |
| 1:20-2:00 | How it works | The README architecture diagram | "Documents are read and extracted. Each finding is retained in Hindsight with tags and the date it actually happened. Questions recall by tag. The readiness briefing uses reflect. A mental model keeps a running picture of the organisation's posture. The database holds what is currently verified; Hindsight holds what the agent has experienced over time." |
| 2:00-2:10 | Close | Repo URL on screen | "To run this on real audits you would need real evidence feeds and a hosted deployment. Today it runs locally on demo data. The code is public." |

## What not to show or say

- No terminal, editor or browser tab showing `.env`, a key or `application.properties`.
- Do not claim a hosted deployment, or that MySQL was used in the demo (it ran on H2).
- Do not present any screen that has not been built.
- Do not frame it as an event or a competition.

## YouTube fields (all scanned, all public)

- **Title:** RiskFix: an audit agent that remembers findings across audit years
- **Description:** An AI compliance agent built on Hindsight memory. It distinguishes remediation
  that was claimed from remediation that was independently verified, and flags controls likely to
  fail again. Demo data only: a fictional company. Code: https://github.com/sivaharish31/RiskFix
  Article: <ARTICLE_URL>
- **Tags:** agent memory, Hindsight, AI agents, compliance, audit, LLM
- **Chapters:** 0:00 The problem, 0:20 Demo, 1:20 How it works, 2:00 Close
- **Visibility:** Public. Not unlisted, not a Drive link.

## Before publishing

- [ ] Captions read in full and corrected
- [ ] Opened in a private window, logged out
- [ ] Row added to `LINKS.md`
