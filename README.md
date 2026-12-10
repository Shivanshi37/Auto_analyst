# Auto-Analyst

[![CI](https://github.com/Shivanshi37/Auto_analyst/actions/workflows/ci.yml/badge.svg)](https://github.com/Shivanshi37/Auto_analyst/actions/workflows/ci.yml)
![Python 3.10](https://img.shields.io/badge/python-3.10-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

Document question answering that checks its own answers.

A normal RAG chatbot returns an answer and leaves you to guess whether
it is grounded in your documents. Auto-Analyst verifies every sentence
of the answer against the retrieved text with an entailment (NLI)
model, retries with more context when the answer does not hold up, and
returns the answer together with a verification report: which
sentences are supported, which are not, a confidence score and the
full execution trace.

**Stack:** FastAPI · LangGraph · ChromaDB + BM25 · DeBERTa-v3 NLI ·
Groq · React + TypeScript · Docker

---

## Results

Measured on this repository's evaluation sets (`eval/`) and a 6-core
desktop CPU. No GPU is used anywhere.

| What | Baseline | Now |
|---|---|---|
| Claim verification accuracy (60 labelled claims) | 0.42 (word overlap) | **0.97** (two-model NLI cascade) |
| Unsupported claims caught | 50% | **100%** |
| Retrieval Hit@1 / Hit@5 (45 questions, 3 papers) | 0.40 / 0.76 (vector search) | **0.60 / 0.84** (hybrid search) |
| Verification time, 17-sentence answer | 22-30 s | **5 s** |
| Off-topic questions refused without an LLM call | 0 of 10 | **10 of 10**, in about 0.1 s |

Also in the repository:

- 87 tests that run in 5 seconds with no network, LLM or model download
- One-command Docker setup (`docker compose up --build`)
- The evaluation scripts, question sets and result tables, in
  [`eval/`](eval/README.md). The text of the three papers is not
  redistributed, so re-running the retrieval evaluation needs your own
  copy of them; the timings were measured by hand

---

## How it works

The pipeline is a LangGraph state graph
([`app/layer6_orchestrator/orchestrator.py`](app/layer6_orchestrator/orchestrator.py)).
Each step is a node that reads a shared state and returns the fields
it changed. The retry is a conditional edge back to retrieval.

```mermaid
graph TD;
    START([question]) --> plan --> retrieve
    retrieve -. nothing indexed .-> END([response])
    retrieve -. nothing relevant .-> no_answer
    retrieve --> generate
    generate -. LLM provider failed .-> END
    generate --> critique
    critique -. answer is "not in the documents" .-> no_answer --> END
    critique --> verify --> assess
    assess -. rejected, attempts left .-> widen_search
    widen_search --> retrieve
    assess --> decide --> END
```

| Node | What it does |
|---|---|
| `plan` | Chooses passage search or whole-document retrieval |
| `retrieve` | Vector search + BM25, fused; drops reference lists; applies a relevance cutoff |
| `generate` | The only LLM call (Groq), with the retrieved context and chat history |
| `critique` | Rule-based quality checks on the answer text |
| `verify` | NLI check of each sentence against the passages; unsupported-sentence ratio; agreement between source files |
| `assess` | Applies the verification mode and computes confidence |
| `widen_search` | Retry with more chunks: 3, then 5, 7, 9 |
| `decide` | Final decision, trust level and recommendation |
| `no_answer` | Returns "not covered by the documents" without scoring |

Before the graph runs, an input guard validates the question and
rejects a short list of known prompt-injection phrases. After it, the run is written to
structured logs, a JSON trace and SQLite.

Only two steps are expensive: generation (one LLM call, 1-2 s) and
verification (local NLI models, 3-9 s). Everything else is rules and
arithmetic that take milliseconds.

---

## Quick start

Needs Docker with Compose, and a free [Groq](https://console.groq.com) API key.

```bash
git clone https://github.com/Shivanshi37/Auto_analyst.git
cd Auto_analyst
cp .env.example .env        # set AUTO_ANALYST_API_KEY and GROQ_API_KEY
docker compose up --build
```

Open http://localhost:8080, upload a PDF or text file, and ask a
question.

- **Two containers.** `backend` is the FastAPI app. `web` is nginx
  serving the built React app and proxying `/api` to the backend. Only
  the web port is published.
- **The API key stays on the server.** nginx adds the `x-api-key`
  header, so the key never reaches the browser.
- **First run.** The embedding model and the two NLI models (about
  1 GB) download once into a volume, so the first one or two answers
  take a couple of minutes. After that, verification takes seconds.
- **Data persists in volumes** (uploads, vector index, logs, models).
  `docker compose down` keeps them; `docker compose down -v` deletes
  them.

---

## Local development

### Backend

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env           # set AUTO_ANALYST_API_KEY and GROQ_API_KEY
uvicorn app.main:app --reload --port 8000
```

Startup takes 30-60 seconds while the embedding model loads. Wait for
`Application startup complete`. Interactive API docs are at
http://127.0.0.1:8000/docs.

### Frontend

```bash
cd web
npm install
cp .env.example .env           # set VITE_API_KEY to the same key
npm run dev                    # http://localhost:5173
```

### Tests

```bash
pytest
```

87 tests in about 5 seconds. The embedding model is replaced by a small
deterministic one, so ChromaDB still performs real similarity search;
the LLM and the NLI model are fakes; everything runs in a temporary
folder. CI runs the tests and the frontend build on every push.

---

## API

All routes are under `/api/v1` and require an `x-api-key` header.
Requests are rate-limited per client.

| Endpoint | Purpose |
|---|---|
| `POST /api/v1/analyze` | Ask a question and run the pipeline |
| `POST /api/v1/upload` | Index a `.pdf` or `.txt` file (max 20 MB) |
| `GET /api/v1/health` | Health check |
| `GET /api/v1/ready` | Liveness probe (does not check the models or the index) |

```bash
curl -X POST http://127.0.0.1:8000/api/v1/upload \
  -H "x-api-key: your-key" -F "file=@paper.pdf"

curl -X POST http://127.0.0.1:8000/api/v1/analyze \
  -H "x-api-key: your-key" -H "Content-Type: application/json" \
  -d '{"query": "What is the weighted quantile sketch used for?", "verification_mode": "balanced"}'
```

### Request

| Field | Meaning |
|---|---|
| `query` | The question, 3 to 1000 characters |
| `verification_mode` | `strict`, `hard` (default), `balanced`, `soft` or `permissive` |
| `messages` | Earlier `user` / `assistant` turns; the last 6 are sent to the LLM |

The mode sets the minimum verification score, from 0.90 (`strict`)
down to 0.25 (`permissive`). `strict`, `hard` and `balanced` retry
when an answer fails; `soft` and `permissive` do not. `hard` accepts
no unverified sentence at all; `balanced` is the practical choice for
long answers.

### Response

A real response, shortened (10 Dec 2026, `balanced` mode, running in
Docker). The verifier confirmed 10 of the answer's 11 sentences and
flagged one:

```json
{
  "status": "completed",
  "processing_time_seconds": 10.015,
  "pipeline_result": {
    "status": "success",
    "retrieval_strategy": "passage_search",
    "final_decision": {
      "approved": true,
      "final_status": "medium_confidence",
      "trust_level": "moderate_trust",
      "generated_response": "## Summary\n- The weighted quantile sketch is a data structure designed to compute approximate quantiles on weighted datasets. ...",
      "recommendation": "Response is reasonably trustworthy but should be reviewed for critical use.",
      "decision_breakdown": {
        "quality_score": 0.69,
        "verification_score": 0.91,
        "hallucination_ratio": 0.09,
        "triangulation_score": null
      },
      "verification_summary": {
        "verified_claims": ["... 10 sentences ..."],
        "partially_verified_claims": [],
        "unverified_claims": ["... 1 sentence ..."]
      }
    },
    "confidence_result": {
      "confidence_score": 0.81,
      "confidence_level": "medium",
      "reliability_grade": "B",
      "excluded_components": ["source_agreement"]
    },
    "metrics_result": {
      "execution_time_seconds": 9.998,
      "retry_count": 0,
      "step_timings": {
        "retrieval": { "duration_seconds": 0.026, "runs": 1 },
        "generation": { "duration_seconds": 1.374, "runs": 1 },
        "verification": { "duration_seconds": 8.589, "runs": 1 }
      }
    },
    "retrieved_sources": [
      { "source": "XG boost research paper.pdf", "chunk_number": 22, "score": 0.5255, "text": "..." }
    ],
    "execution_trace": ["planning_completed", "retrieval_completed", "...", "decision_completed"]
  }
}
```

When the documents do not cover the question, `final_decision` has
`"final_status": "no_answer"`, no `approved` field and `null` scores.
An LLM provider failure fails the request once; it is never scored as
an answer.

---

## Retrieval

The planner routes each question to one of two strategies.

**Passage search**, for questions about a fact:

1. Vector search (`all-MiniLM-L6-v2`, cosine) finds chunks that mean
   the same as the question.
2. If the best match is below 0.25 similarity, the documents are not
   about the question. The pipeline answers "not in the documents"
   without calling the LLM.
3. BM25 keyword search finds chunks with the question's exact terms,
   which embeddings are weak at: names, acronyms, numbers.
4. Reference-list chunks are dropped.
5. The two rankings are merged with reciprocal rank fusion.

**Whole-document retrieval**, for "summarise this paper": no single
passage resembles such a question, so the retriever samples chunks
across one document (the opening, the end and evenly spaced chunks in
between). The document is the one the question names, or the most
recently uploaded.

Documents are split on sentence boundaries into 1000-character chunks
with a 200-character overlap.

| 45 questions over three papers | Hit@1 | Hit@3 | Hit@5 |
|---|---|---|---|
| Vector search only, no overlap | 0.40 | 0.67 | 0.76 |
| Hybrid search, overlap, reference filter | **0.60** | **0.82** | **0.84** |

The relevance cutoff blocks all 10 off-topic questions in the set and
1 of the 45 answerable ones.

---

## Verification

The answer is split into sentences, and each sentence is checked
against the retrieved passages by an NLI model that decides whether
the passage entails it.

- **Two premise sizes.** A three-sentence window around the best match
  is tried first, then whole chunks for sentences the window did not
  confirm. Multi-sentence claims need the larger premise.
- **Two models.** A small DeBERTa-v3 model checks every sentence. The
  base model is only asked about sentences the small one did not
  confirm. This is faster than the base model alone and scored at
  least as well on the labelled set.
- **No second LLM call.** Verification is local, deterministic and
  costs nothing per request.

| Method (60 labelled claims) | Accuracy | Unsupported-claim recall |
|---|---|---|
| Word overlap >= 70% (the original verifier) | 0.42 | 0.50 |
| Base NLI model, whole passage | 0.95 | 1.00 |
| **Small model, then base model (used here)** | **0.97** | **1.00** |

The full comparison of nine configurations is in
[`eval/README.md`](eval/README.md).

### Scores in the response

| Score | How it is computed |
|---|---|
| `verification_score` | Share of the answer's sentences the NLI check supports (entailment of 0.5 or more) |
| `hallucination_ratio` | Share of sentences it could not support; the severity label also considers overconfident phrasing |
| `agreement_score` | Cosine similarity between the retrieved text of different source files; `null` with a single source |
| `confidence_score` | Weighted combination of quality, verification, hallucination, source agreement, retrieval similarity and the mode's pass/fail. Components that could not be measured are dropped and the rest rescaled |

### Speed

| Answer length | Base model only | Cascade |
|---|---|---|
| 10-11 sentences | 14 s | 5.5-7.7 s |
| 12 sentences | 17 s | 3.0-4.4 s |
| 17 sentences | 22-30 s | 5.1 s |

The small model takes about 50 ms per check against 120 ms for the
base model, and most sentences of a good answer are confirmed by it.

---

## Engineering decisions

- **NLI instead of an LLM judge.** A second LLM call would add cost,
  latency and a second source of hallucination. A local entailment
  model gives a per-sentence verdict that is reproducible and can be
  measured against labelled data.
- **Measure before changing.** The retrieval and verification changes
  in this version were accepted or rejected on the evaluation sets. ONNX
  Runtime and 8-bit quantization were both tried for speed and
  rejected: the first was not reliably faster on this CPU, the second
  changed the model's outputs too much.
- **LangGraph for the control flow.** The pipeline was first a
  hand-written loop (see the first commit). Moving it to a state graph
  made the retry and the early exits explicit edges that can be tested
  one by one.
- **Fail closed.** An off-topic question, an empty index and a
  provider outage each have their own exit. None of them produces a
  scored answer.
- **Secrets stay server-side.** In the Docker setup the API key is
  injected by nginx and is not in the JavaScript bundle.
- **Hermetic tests.** The suite needs no network, so it runs the same
  way on a laptop and in CI.

---

## Project layout

```
app/
  main.py                  FastAPI app
  layer1_input_guard/      input validation, injection blocking
  layer2_planner/          chooses the retrieval strategy
  layer3_rag/              embeddings, ChromaDB, BM25, retrieval, generation
  layer4_critic/           rule-based critique and quality score
  layer5_verification/     NLI verification, hallucination ratio, source agreement
  layer6_orchestrator/     LangGraph pipeline
  layer7_decision/         confidence, final decision, no-answer result
  layer8_observability/    logging, metrics, SQLite, traces
  llm/                     LLM provider clients
  service/                 document ingestion and text extraction
  utils/                   sentence-aware text splitter
edge/                      API routes, authentication, rate limiting
tests/                     pytest suite
eval/                      evaluation sets, scripts and results
web/                       React + TypeScript frontend
Dockerfile                 backend image
docker-compose.yml         backend + nginx
```

---

## Scope and roadmap

The project is a single-node service built to study one question: how
far answer verification can go without a second LLM call. Its current
boundaries, and what comes next:

- **Evaluation data.** Both sets were written for this project (60
  claims, 45 questions). They are large enough to rank methods; the
  next step is a larger set sampled from real usage.
- **Query understanding.** The planner is rule-based, and retrieval
  searches with the latest question only. Next: an LLM classification
  step and rewriting follow-up questions from the chat history.
- **Scoring.** The quality and confidence scores use fixed weights.
  Next: calibrate them against labelled answer correctness.
- **Conversation state and streaming.** The client sends the chat
  history with each request and receives the answer in one response.
  Next: a LangGraph checkpointer and streamed node events.
- **Scale.** The BM25 index and the rate limiter live in process
  memory, which suits one instance and a few thousand chunks. A
  multi-instance deployment would move both to a shared store.
- **Formats and providers.** PDF and plain text are supported. Groq is
  the tested provider; OpenAI and Together clients are included.

---

## License

[MIT](LICENSE)
