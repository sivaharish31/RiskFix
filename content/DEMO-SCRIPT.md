# Demo script: the 60-second run

Everything on screen is **demo data**: a fictional company, Nexora Technologies. Say so in the
first sentence of any recording.

## 0. Before you present

Three services up (see `docs/RUN-LOCAL.md`), then from the repository root:

```powershell
.\scripts\demo-reset.ps1 -Clean   # empty backend DB, seed 3 documents in order, assert, exit 0
.\scripts\demo-reset.ps1          # re-run any time: still exits 0, still verifies
```

It takes a few minutes (about a minute per document). It prints the findings table after
each upload and fails loudly, naming the failing service or the failed assertion. **Do not
present from a run that did not end in `SEEDED AND VERIFIED`.**

### Pre-flight checklist

- [ ] `demo-reset.ps1` ran green, last line `SEEDED AND VERIFIED`
- [ ] Called `GET /api/readiness?targetYear=2027` once. The first call takes 10-14 s, then it is
      cached for 10 minutes. Do this inside the 10 minutes before you start
- [ ] Asked one chat question to warm the model
- [ ] Reloaded the dashboard, waited for the numbers to settle, and **FIND-001 reads 2025**
- [ ] No terminal, editor tab or browser tab showing `.env`, an API key or `application.properties`
      anywhere in frame
- [ ] The word "demo data" is visible or spoken
- [ ] Notifications off; browser zoom set so the chips are legible

### Two things learned the hard way

1. **Give each screen a beat before you speak.** The dashboard stat cards animate up from 0
   and take about two seconds to settle. Start talking at once and the first frames of the
   recording show zeros.
2. **FIND-001 must read `2025`, not `2024`.** `2024` means the page is showing the built-in
   offline fallback instead of the database (issue #11). It is the fastest way to tell whether
   what is on screen is real. If you see `2024`, reload and check again.

## 1. The 60 seconds

Tab names are the labels in the left navigation.

| beat | at | screen | say / point at | expected on screen |
|---|---|---|---|---|
| 1 | 0:00 | **Overview** | "Three audit cycles of fictional demo data." Pause two seconds first | FIND-001 reads **2025** |
| 2 | 0:08 | **AI assistant** | Ask: "Did we have any previous problems with access control, and are they resolved?" | A memory-backed answer with about 8 chips. It cites the 14 contractor accounts from 2024 and the independent re-performance on 14 Oct 2025 |
| 3 | 0:25 | **Compare responses** | Same question, memory on and off, side by side. Point at the memory count on each side | Left 0 memories, right about 8. This is the strongest 20 seconds: let the screen argue, do not narrate over it |
| 4 | 0:38 | **Remediation risk** | FIND-002: remediation was recorded in 2025, its evidence was never verified, and the line reads "recurred as FIND-007" | The risk was flagged before it recurred |
| 5 | 0:52 | **Audit readiness** | `predictedRecurrence` on BR-04 and DR-02 | Provenance chips under each claim |

If a screen misbehaves, the same data is demoable at `http://localhost:8000/docs`
(FastAPI's interactive page): a poor video but a true one. Never fake an answer.

### Honest framing, whenever asked

- The demo ran on the **H2 profile**, locally, three services. Not deployed.
- Remediation risk and `predictedRecurrence` are computed deterministically from the data.
  No model is asked to predict anything.

## 2. What reset does not reset

`-Clean` empties the **backend database**. It does **not** empty Hindsight.

- The memory bank is cumulative by design and cannot be rewound. Each upload gets a new
  `doc:<id>`, so uploading the same file twice stores it twice. Recall deduplicates, so
  answers are unaffected.
- Consequence for the demo: a seeded run starts on a bank that already holds all three audit
  years, so the memory timeline will **not** visibly deepen across the three uploads. A
  genuinely fresh bank would show that, at the cost of early questions having no history to
  recall.
- The AI service also keeps `ai-memory/data/mental-model-snapshots.json` and an in-process
  readiness cache. A true reset has to account for both.
- **Chosen mode: accumulated bank (the current default).** This is the lead's call together with
  Member 3 (issue #29). If it changes to a fresh bank, update this line and the beat 2 and
  beat 3 expectations above, because the first answers will have less history.

The script prints the bank id at the end, so you always know which bank you are standing on.

## 3. Fallbacks

| symptom | cause | do this |
|---|---|---|
| Script says "AI service is NOT up" | `uvicorn` not running or `.env` keys missing | Start it, check `http://localhost:8000/health` shows both `*Reachable: true` |
| Script says "Hindsight is NOT up" | Wrong key type | `HINDSIGHT_API_KEY` must be a Hindsight Cloud key |
| An upload retries | Extraction is a model call and is not deterministic | The script retries twice, then stops. Do not present a state it did not verify |
| Readiness spins for 10-14 s | Cold cache | Call it once during pre-flight |
| Dashboard shows FIND-001 as 2024 | Offline fallback data | Reload |
