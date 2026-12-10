# Auto-Analyst — Frontend

React + TypeScript + Vite client for the Auto-Analyst multi-agent
research and decision-intelligence backend.

The backend was not modified. This client is written against the API
exactly as it exists.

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

> **Windows:** start the backend with UTF-8 stdio, or every request fails
> with a 500. See [Known backend issues](#known-backend-issues).
>
> ```powershell
> $env:PYTHONIOENCODING="utf-8"; $env:PYTHONUTF8="1"
> python -m uvicorn app.main:app --port 8000
> ```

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
│   ├── Pipeline/     multi-agent stage visualisation
│   ├── Metrics/      verification report, score cards, claims
│   ├── Developer/    trace, timings, events, raw JSON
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
`verification_mode`, `messages` — and nothing else.

---

## Verified against the live backend

The response types in `src/types/api.ts` were checked field-by-field
against a real `200` response. All of these render from real data:

Quality · Verification · Confidence · Agreement · Conflict ·
Hallucination ratio · Trust level · Hallucination risk · Confidence
level · Reliability grade · Pipeline health · Recommendation ·
Explainability summary · Trust summary · Calibration warnings ·
Execution time · Retry count · Claim buckets · Execution trace ·
Step timings · Pipeline events

---

## Deliberate deviations from the brief

These are places where the request could not be met literally without
changing the backend. Each is surfaced in the UI rather than faked.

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

### 3. Four Developer-panel items are not obtainable

Retrieved documents, similarity scores, chunk IDs and the generation
prompt are **not returned** by `/analyze`.

The orchestrator builds a full `execution_payload` containing all of
them (`orchestrator.py:668`) but returns only a subset
(`orchestrator.py:770`):

```
status · query_id · final_decision · confidence_result
metrics_result · execution_trace
```

The full payload goes to the log files, the SQLite store and
`TraceExporter` only. The Retrieval tab explains this and points at
`logs/traces/`, keyed by `query_id`. Exposing them means adding those
keys to the orchestrator's return value — a backend change.

### 4. Provider / temperature / top-p / max tokens are not sent

`AnalyzeRequest` has no such fields, and `edge/gateway.py:108`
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

## Known backend issues

Found while integrating. **Not fixed** — the backend was out of scope —
but the frontend is built to avoid or absorb each one.

### A. Verification modes: the API contradicts itself

Two components define the vocabulary:

| Location | Value |
| --- | --- |
| `layer1_input_guard/validator.py:104` | `ALLOWED_MODES = ["hard", "soft"]` |
| `layer5_verification/verification_strategy.py:60` | `strict`, `hard`, `balanced`, `soft`, `permissive` |

Validation runs first, so **only `hard` and `soft` are reachable**. The
other three are implemented but unreachable.

Worse, `edge/gateway.py:137` declares:

```python
verification_mode: Optional[str] = "balanced"
```

A client that omits the field gets `"balanced"`, which the validator
then rejects with **HTTP 400 — the default value fails its own
validator**.

*Handled by:* `src/config/verificationModes.ts` is the single source of
truth. Only accepted modes are offered in the composer; the blocked ones
appear struck-through in Settings with the reason. An explicit mode is
always sent, so the broken default is never hit. To enable a mode, add
it to `ALLOWED_MODES` and flip `accepted: true` — no other change.

The UI labels map to real thresholds:

| UI label | Sent | Min score | Retries |
| --- | --- | --- | --- |
| Fast | `soft` | 0.45 | no |
| Strict | `hard` | 0.75 | yes |

### B. Emoji logging crashes the pipeline on Windows

`layer8_observability/logger.py` prints emoji (`📝`, `❌`). On a Windows
console using cp1252 this raises `UnicodeEncodeError`.

`UnicodeEncodeError` subclasses `ValueError`, so it is swallowed by the
`except ValueError` handler in `edge/gateway.py:432`, whose own error
logger then prints another emoji and raises again — producing a bare
**HTTP 500 in ~8 ms with the real cause hidden**. The pipeline never
runs.

*Workaround:* start the backend with `PYTHONIOENCODING=utf-8` and
`PYTHONUTF8=1` (see Quick start). A permanent fix would be to remove the
emoji or attach a UTF-8 stream handler.

### C. `execution_trace` accumulates across retries

The trace list is not cleared between attempts, so a run with one retry
returns 23 entries with 12 unique values.

*Handled by:* stage resolution de-duplicates via a `Set`. The Developer
panel intentionally shows the raw list, since the repetition is a useful
signal that a retry happened.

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
