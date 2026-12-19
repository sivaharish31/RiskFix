# Deploying RiskFix

> **Not used for the submission.** The team decided not to deploy; the demo runs locally
> (`RUN-LOCAL.md`). Kept for reference only, so its steps and the 18 December deadline
> below may be out of date.

Two deployable pieces today: the **frontend** (static) and the **AI & memory service**
(Python). The **backend** needs a Java host plus MySQL and comes last.

Deadline: **18 December, 23:59**.

---

## What a deploy actually gives you

| Deployed | Judges see |
|---|---|
| Frontend only | The UI in demo mode. The assistant replies "backend not connected". **No Hindsight.** |
| Frontend + AI service | Public `/docs` where anyone can call `/answer` and `/patterns/recurring` and watch real memory come back. |
| All three | The full product. |

Keep the **judge demo local**. It is faster, has no cold start, and is allowed.
Deployment is the backup, and the link for the article.

---

## 1. Frontend — Cloudflare Pages or Vercel

| Setting | Value |
|---|---|
| Root directory | `frontend` |
| Build command | `npm run build` |
| Output directory | `dist` |
| Node version | 20 or newer |

**Blocked on one change Member 1 owns.** `frontend/src/App.tsx:14` is:

```ts
const API = "http://localhost:8080";
```

A deployed page can only ever reach the visitor's own machine with that. It needs:

```ts
const API = import.meta.env.VITE_API_URL ?? "http://localhost:8080";
```

Then set `VITE_API_URL` in the host's environment variables. Until that lands, a
deployed frontend runs in demo mode only — still worth having as a link, but it
shows nothing of the memory layer.

---

## 2. AI & memory service — Render or Railway

A `Dockerfile` lives in `ai-memory/`. Both hosts will detect and use it.

| Setting | Value |
|---|---|
| Root directory | `ai-memory` |
| Build | Dockerfile (auto-detected) |
| Start | from the Dockerfile — binds `$PORT` |
| Health check path | `/health` |

Without Docker, the native build works too:

- Build: `pip install -r requirements.txt`
- Start: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`

### Environment variables

Set these in the host dashboard. **Never commit them.**

| Variable | Value |
|---|---|
| `GEMINI_API_KEY` | your Gemini key |
| `HINDSIGHT_API_KEY` | Hindsight **Cloud** key (not an inference key — see HINDSIGHT-NOTES.md) |
| `HINDSIGHT_BANK_ID` | `nexora-demo` |
| `STUB_EXTRACTION` | `false` |
| `STUB_MEMORY` | `false` |
| `STUB_ANSWER` | `false` |
| `ALLOWED_ORIGINS` | *leave unset* unless the browser must call this service directly |

Check it came up: `GET https://<your-service>/health` should return
`{"status":"ok","geminiReachable":true,"hindsightReachable":true,"bankId":"nexora-demo"}`.

If `status` is `stubbed`, a `STUB_*` variable is still true. If `hindsightReachable`
is false, the key is an inference key rather than a Cloud key.

---

## 3. Backend — later

Needs a Java 21 host and a managed MySQL. Render and Railway both do this.
Set `spring.datasource.*` from host environment variables and point
`riskfix.ai-service.url` at the deployed AI service. Do not deploy it until the
three open review items on PR #2 are in.

---

## Two things that will bite

**Cold starts.** Render's free tier sleeps after 15 minutes idle and takes ~50
seconds to wake. A judge clicking a cold link watches a spinner. Open the link
yourself two minutes before any demo, or pay for the always-on tier for a day.

**A public AI endpoint spends your money.** `/answer` and `/extract` call Gemini
and Hindsight on every request. Your Hindsight credit is the $50 promo. Do not put
the service URL in the published article or video, or put a shared secret header
in front of it.

---

## Order of work

1. Merge PR #4 (plain-prose answers).
2. Member 1: the `VITE_API_URL` one-liner.
3. Deploy the AI service, confirm `/health`.
4. Deploy the frontend with `VITE_API_URL` pointing at the backend once it exists.
5. Backend last, after its review items land.
