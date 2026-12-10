# Auto-Analyst — Frontend

React + TypeScript + Vite client for the Auto-Analyst backend: ask
questions about uploaded documents and see the verification report for
each answer.

---

## Quick start

```bash
cd web
npm install
cp .env.example .env      # then fill in VITE_API_KEY
npm run dev               # http://localhost:5173
```

The backend must be running separately:

```bash
# from the repository root
uvicorn app.main:app --reload --port 8000
```

### Configuration

| Variable | Purpose |
| --- | --- |
| `VITE_BACKEND_URL` | Where FastAPI listens. Used by the dev proxy. Default `http://127.0.0.1:8000`. |
| `VITE_API_BASE` | Gateway prefix. Default `/api/v1`. |
| `VITE_API_KEY` | Value of `AUTO_ANALYST_API_KEY` from the backend `.env`. Also settable at runtime in Settings → Connection. |

`edge/auth.py` requires an `x-api-key` header on **every** `/api/v1`
route, including `/health`. Without a key the app cannot do anything, so
it prompts on first load.

> Anything in a `VITE_*` variable is compiled into the client bundle and
> is therefore public. Fine for local development; for a real deployment
> terminate the key at a server-side proxy instead.

### Scripts

| Command | Description |
| --- | --- |
| `npm run dev` | Dev server with HMR and the `/api` proxy |
| `npm run build` | Typecheck then production build to `dist/` |
| `npm run preview` | Serve the production build |
| `npm run typecheck` | Types only |

---

## Architecture

```
src/
├── components/
│   ├── Chat/         transcript, markdown, composer, empty state
│   ├── Sidebar/      history, search, pin/rename/delete
│   ├── Pipeline/     pipeline stage visualisation
│   ├── Metrics/      verification report, score cards, claims
│   ├── Developer/    trace, timings, events, retrieved chunks, raw JSON
│   ├── Upload/       dropzone, ingestion status, preview
│   ├── Settings/     connection, verification, model, appearance, data
│   └── common/       Button, Modal, Toaster, Skeleton, Controls, Icons
├── config/           verificationModes.ts — mode registry
├── hooks/            useAnalyze, usePipelineProgress, useTypewriter, …
├── pages/            ChatPage — application shell
├── services/         apiClient, analyzeService, uploadService, healthService
├── store/            chatStore, settingsStore, uploadStore, toastStore (Zustand)
├── styles/           theme tokens, global reset, markdown
├── types/            api.ts mirrors the Python contract 1:1
└── utils/            metrics.ts, pipeline.ts, format, tokens, storage
```

Two files carry most of the domain knowledge:

- **`utils/metrics.ts`** — the only place raw `pipeline_result` is
  translated into view models. It never invents a value: a field the
  backend omitted renders as `—`.
- **`utils/pipeline.ts`** — binds each visual stage to the real
  `execution_trace` token and `step_timings` keys that prove it ran.

### Endpoints used

| Method | Path | Used by |
| --- | --- | --- |
| `POST` | `/api/v1/analyze` | every chat turn |
| `POST` | `/api/v1/upload` | document ingestion |
| `GET` | `/api/v1/health` | connection indicator |

Request body is exactly what `AnalyzeRequest` declares — `query`,
`verification_mode`, `messages` — and nothing else. All five
verification modes are accepted; the default is `hard`.

---

## Verified against the live backend

The response types in `src/types/api.ts` were checked field-by-field
against a real `200` response. All of these render from real data:

Quality · Verification · Confidence · Agreement · Conflict ·
Hallucination ratio · Trust level · Hallucination risk · Confidence
level · Reliability grade · Pipeline health · Recommendation ·
Explainability summary · Trust summary · Calibration warnings ·
Execution time · Retry count · Claim buckets · Execution trace ·
Step timings · Pipeline events · Retrieved chunks

An honest "not in the documents" reply (`final_status: "no_answer"`)
shows a **No answer found** badge, no grade, and `—` for every score.

---

## Limits of the current API

Things the UI cannot do because the backend does not offer them. Each
is stated in the UI rather than faked.

### 1. Streaming is a reveal animation, not network streaming

There is no SSE or WebSocket endpoint. `/analyze` runs the entire
pipeline and returns one JSON document. The client animates the text in
after it arrives (`useTypewriter`).

**Stop generation is real** — it aborts the in-flight request via
`AbortController`. The server-side pipeline has no cancellation
mechanism and continues to completion, so the UI says "stopped" rather
than claiming the work was halted.

Genuine streaming needs a backend endpoint that yields tokens.

### 2. Pipeline progress is estimated while in flight, measured after

No incremental progress is emitted. While a request is running the
stages advance on a projected schedule and the panel is labelled
**estimated**. Once the response lands the projection is discarded and
replaced by `resolveStagesFromResult`, which reads the real
`execution_trace` and `step_timings`. Stages the backend never reported
show as *not reached*, never as done.

### 3. The generation prompt is not shown

`/analyze` returns the retrieved chunks (`retrieved_sources`, shown in
the Developer panel's Retrieval tab with file, chunk number and
similarity) but not the prompt sent to the LLM. The full record of a
request is written server-side to `logs/traces/`, keyed by `query_id`.

### 4. Provider / temperature / top-p / max tokens are not sent

`AnalyzeRequest` has no such fields, and `edge/gateway.py`
constructs `Orchestrator(provider="groq")` once at import time. These
four controls are persisted as preferences and grouped under a banner
stating plainly that they are not transmitted. Wiring them requires
backend API changes.

### 5. Uploaded-file list is client-side

The API offers upload only — no list, delete, or fetch. So the list
shows what *this browser* uploaded, and "remove" clears the local entry
without deleting `data/uploads/…` or its ChromaDB embeddings. The panel
says so. Documents ingested elsewhere are still searchable by the
retriever even though they cannot be listed.

### 6. Token counts are estimates

No tokenizer-accurate usage is returned. The backend derives its own
`token_count` from `len(response.split())`. Counts shown are labelled
approximate and must not be used for billing.

---

## Notes

- **Accessibility** — focus trapping and restoration in dialogs, ARIA
  roles on meters/progress/tabs, keyboard-only operation, visible focus
  rings, and `prefers-reduced-motion` honoured globally (it also
  disables the reveal animation).
- **Security** — raw HTML is not enabled in the Markdown renderer. Model
  output is untrusted, and `rehype-raw` would be an XSS vector. Markdown
  image syntax still works.
- **Resilience** — `ErrorBoundary` wraps each panel, so a malformed
  payload degrades one section instead of blanking the app. Requests
  interrupted by a reload are settled on rehydration rather than
  spinning forever.
- **Shortcuts** — `Ctrl/Cmd+K` new chat, `Ctrl/Cmd+B` toggle sidebar,
  `Enter` send, `Shift+Enter` newline, `Ctrl/Cmd+Enter` always sends.
