# Auto-Analyst

A document question-answering backend built as a LangGraph state
graph. The graph retrieves passages, generates an answer with an LLM,
verifies every sentence of it with an NLI model, and loops back to
retrieval when the answer does not hold up.

You upload PDF or text files and ask a question. The response contains
the answer, which sentences were and were not supported by the
documents, reliability scores, and a trace of the graph nodes that
ran.

It is a Python backend with a small web interface for trying it out.

## Tech stack

| Area | Used |
|---|---|
| Orchestration | LangGraph `StateGraph`: typed state, conditional edges, retry loop |
| Language and API | Python 3.10, FastAPI, Pydantic |
| Retrieval | ChromaDB vector search, BM25 keyword search, reciprocal rank fusion |
| Embeddings | sentence-transformers (`all-MiniLM-L6-v2`) |
| Generation | Groq LLM API |
| Verification | Two DeBERTa-v3 NLI models, run locally on CPU with PyTorch |
| Storage | ChromaDB (vectors), SQLite (run history), JSON files (logs and traces) |
| Testing and delivery | pytest, GitHub Actions, Docker and Docker Compose |
| Interface | A React web client (see [Interface](#interface)) |

---

## LangGraph orchestration

The whole pipeline is one graph, defined in
[`app/layer6_orchestrator/orchestrator.py`](app/layer6_orchestrator/orchestrator.py).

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

### State

`PipelineState` is a `TypedDict` shared by all nodes. It holds the
input (question, verification mode, chat history), the retry counter
and current `top_k`, the output of each step (retrieved chunks,
answer, critic, verification, hallucination, triangulation and
confidence results), and the flags the routing functions read
(`wants_retry`, `nothing_relevant`, `error`).

Each node is a method that receives the state and returns only the
fields it changed; LangGraph merges them into the state.

`execution_trace` is declared with a reducer
(`Annotated[List[str], operator.add]`). A node returns only its own
trace entries and LangGraph appends them, so no node needs to read the
list to extend it. `widen_search` replaces the list with `Overwrite`,
so the trace in the response describes the attempt that produced the
answer and not the rejected ones.

### Nodes

| Node | What it does |
|---|---|
| `plan` | Picks passage search or whole-document retrieval, using regex rules |
| `retrieve` | Hybrid retrieval (vector search and BM25, merged) and context building |
| `generate` | Calls the LLM with the retrieved passages and the chat history |
| `critique` | Rule-based checks on the answer text, and a quality score |
| `verify` | NLI check of each sentence, hallucination ratio, source triangulation |
| `assess` | Compares the result with the chosen verification mode; computes confidence; sets `wants_retry` |
| `widen_search` | Increments the retry counter so the next retrieval fetches more chunks |
| `decide` | Builds the final result |
| `no_answer` | Returns "the documents do not cover this", without scores |

### Conditional edges

Four routing functions decide where the graph goes next:

| After | Goes to | When |
|---|---|---|
| `retrieve` | `generate` | Relevant chunks were found |
| | `no_answer` | Documents exist, but none is about the question (the LLM is not called) |
| | `END` | Nothing has been indexed; the request fails with a clear message |
| `generate` | `critique` | The LLM returned an answer |
| | `END` | The LLM provider failed; the failure is not scored as an answer |
| `critique` | `verify` | The answer makes claims to check |
| | `no_answer` | The answer itself says the information is not in the documents |
| `assess` | `widen_search` | The answer failed the verification mode and attempts remain |
| | `decide` | The answer passed, or the retries are used up |

### Retry loop

`widen_search -> retrieve` is the only cycle. Each attempt retrieves
more chunks (3, then 5, 7, 9), so a retry gives the LLM more context;
it is not the same request repeated. There are at most 3 retries. If
the answer still fails, it is returned with `approved: false`. The
graph's recursion limit is set to 50; the longest path, four attempts,
is 25 node executions.

### Per-request context

The compiled graph is built once and reused. Things that belong to one
request (the metrics collector and the query id) are not graph state
and are not stored on the orchestrator. They are passed as LangGraph
runtime context: a `PipelineContext` dataclass declared as the graph's
`context_schema` and read by nodes through `Runtime`. Concurrent
requests therefore do not share them. Step timings are added up across
retries, and the collector is thread-safe.

### Scope of the LangGraph use

- The control flow is fixed by the graph. The LLM writes the answer;
  it does not choose which node runs next, and there are no tool calls
  or multiple agents.
- No checkpointer and no streaming yet: the client sends the chat
  history with each request and gets the answer in one response.
- The first commit has the same pipeline as a hand-written loop. It
  was moved to LangGraph so that the retry and the early exits are
  explicit edges, each with its own test (see [Testing](#testing)).

Before the graph runs, the question is validated and checked against a
short list of blocked phrases.

---

## RAG pipeline

### Document ingestion

1. Text is extracted from the uploaded `.pdf` (pypdf) or `.txt` file.
2. It is split on sentence boundaries into chunks of about 1000
   characters, with a 200-character overlap so a fact near a boundary
   appears whole in one chunk.
3. Each chunk is embedded with sentence-transformers and stored in
   ChromaDB with its file name and position.

Uploading a file with the same name replaces its earlier chunks.

### Hybrid retrieval

For a question about a fact:

1. Vector search returns the 20 chunks closest to the question
   (cosine similarity).
2. If the best one is below 0.25, the question is treated as not
   covered by the documents and the LLM is not called.
3. BM25 keyword search ranks the chunks by exact terms. This helps
   with names, acronyms and numbers, where embeddings are weak.
4. Chunks that look like a reference list are removed.
5. The two rankings are merged with reciprocal rank fusion.

For a question about a whole document ("summarise this paper"),
passage search does not work, because no passage resembles the
question. Chunks are taken from across one document instead: the
start, the end and evenly spaced chunks in between.

### Generation

One LLM call per attempt (Groq), with the retrieved passages, the
question and the last 6 turns of the conversation. Failed calls are
retried with backoff; a provider failure ends the request with an
error and is never scored as an answer.

---

## Answer verification

### Sentence-level NLI check

The answer is split into sentences. For each sentence the most similar
passages are found, and an NLI model decides whether a passage entails
the sentence. An entailment score of 0.5 or more counts as supported.

- **Two premise sizes.** A three-sentence window around the best match
  is tried first, then the whole chunk. Sentences that summarise
  several source sentences need the larger text.
- **Two models.** A small DeBERTa-v3 model checks every sentence. The
  base model runs only on sentences the small one did not confirm.
  This is what reduced verification time (see [Evaluation](#evaluation)).

Verification runs locally and does not use a second LLM call.

### Hallucination detection

`hallucination_ratio` is the share of the answer's sentences that the
NLI check could not support. A severity label (low to high) is derived
from that ratio and from a keyword check for overconfident phrasing
such as "guaranteed" or "studies show".

### Source triangulation

When the retrieved passages come from more than one file, the text
from each file is embedded and the files are compared with cosine
similarity, giving an `agreement_score`. With a single file the score
is `null` and is left out of the confidence calculation.

### Confidence and reliability

| Field | Meaning |
|---|---|
| `verification_score` | Share of sentences supported by the NLI check |
| `hallucination_ratio` | Share of sentences not supported |
| `agreement_score` | Similarity between the text retrieved from different files |
| `quality_score` | Rule-based score for the answer text (length, structure, vague wording) |
| `confidence_score` | Weighted average of verification (0.25), quality (0.25), hallucination (0.15), source agreement (0.15), retrieval similarity (0.10) and the mode's pass/fail (0.10). Components that could not be measured are dropped and the rest rescaled |

The `verification_mode` of a request (`strict`, `hard`, `balanced`,
`soft`, `permissive`) sets the minimum verification score, from 0.90
down to 0.25. `strict`, `hard` and `balanced` trigger the retry loop
when an answer fails; the other two return the first answer.

The confidence weights are fixed values chosen by hand. They have not
been calibrated against answer correctness.

---

## Evaluation

This section is about measurements made with the real models. The
automated tests are separate and are described under
[Testing](#testing).

The scripts, question sets and full result tables are in
[`eval/`](eval/README.md). Both sets are small and were written by
hand for this project. The numbers are useful for comparing one method
with another; they do not say how the system performs on other
documents.

**Verification**, 60 labelled claims (30 supported, 30 not):

| Method | Accuracy | Unsupported claims caught |
|---|---|---|
| Word overlap of 70% or more (first version) | 0.42 | 0.50 |
| Base NLI model, whole passage | 0.95 | 1.00 |
| Small model, then base model (current) | 0.97 | 1.00 |

**Retrieval**, 45 questions over three research papers:

| Method | Hit@1 | Hit@3 | Hit@5 |
|---|---|---|---|
| Vector search only, no chunk overlap (first version) | 0.40 | 0.67 | 0.76 |
| Vector + BM25, overlap, reference filter (current) | 0.60 | 0.82 | 0.84 |

The 0.25 relevance cutoff stops all 10 off-topic questions in the set
and also 1 of the 45 answerable ones.

The text of the three papers is not included in the repository, so
re-running the retrieval evaluation needs your own copy.

**Verification time**, measured by hand on a 6-core CPU:

| Answer length | Base model only | Small model first |
|---|---|---|
| 10-11 sentences | 14 s | 5.5-7.7 s |
| 12 sentences | 17 s | 3.0-4.4 s |
| 17 sentences | 22-30 s | 5.1 s |

Two things tried for speed that did not work: ONNX Runtime was not
reliably faster than PyTorch on this CPU, and 8-bit quantization
changed the model's outputs too much.

---

## Backend

### API

All routes are under `/api/v1`, need an `x-api-key` header, and pass
through an in-memory rate limiter (10 requests per minute per client).
Request and response bodies are Pydantic models, and FastAPI serves
the OpenAPI docs at `/docs`.

| Endpoint | Purpose |
|---|---|
| `POST /api/v1/analyze` | Ask a question |
| `POST /api/v1/upload` | Index a `.pdf` or `.txt` file (max 20 MB) |
| `GET /api/v1/health` | Health check |
| `GET /api/v1/ready` | Returns `true` when the server is up |

```json
{
  "query": "What is the weighted quantile sketch used for?",
  "verification_mode": "balanced",
  "messages": []
}
```

A shortened response from a real run (10 Dec 2026). Ten of the eleven
sentences were supported and one was not:

```json
{
  "status": "completed",
  "processing_time_seconds": 10.015,
  "pipeline_result": {
    "status": "success",
    "retrieval_strategy": "passage_search",
    "final_decision": {
      "approved": true,
      "generated_response": "## Summary\n- The weighted quantile sketch is a data structure designed to compute approximate quantiles on weighted datasets. ...",
      "decision_breakdown": {
        "quality_score": 0.69,
        "verification_score": 0.91,
        "hallucination_ratio": 0.09
      },
      "verification_summary": {
        "verified_claims": ["... 10 sentences ..."],
        "unverified_claims": ["... 1 sentence ..."]
      }
    },
    "confidence_result": { "confidence_score": 0.81 },
    "metrics_result": {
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

If the documents do not cover the question, `final_decision` has
`"final_status": "no_answer"` and no scores.

### Code structure

Each pipeline stage is its own package, and the orchestrator is the
only module that knows the order they run in.

```
app/
  main.py                  FastAPI app
  layer1_input_guard/      input validation
  layer2_planner/          chooses the retrieval strategy
  layer3_rag/              embeddings, ChromaDB, BM25, retrieval, generation
  layer4_critic/           rule-based checks and quality score
  layer5_verification/     NLI verification, hallucination ratio, triangulation
  layer6_orchestrator/     LangGraph pipeline
  layer7_decision/         confidence score and final result
  layer8_observability/    logs, timings, SQLite, traces
  llm/                     LLM client
  service/                 document ingestion and text extraction
  utils/                   text splitter
edge/                      API routes, API-key check, rate limiting
tests/                     pytest suite
eval/                      evaluation sets, scripts and results
web/                       web interface
```

### Logging and traces

Every request gets a query id, and each run records:

- a JSON Lines log of the steps (`logs/<date>/<query_id>.jsonl`);
- a trace file with the plan, the retrieved chunks, the answer and the
  scores (`logs/traces/<query_id>_trace.json`);
- a row in SQLite (`logs/query_history.db`) with the outcome and
  metrics;
- per-step timings in the response itself, summed across retries.

### Testing

```bash
pytest
```

93 automated tests, about 5 seconds. These are software tests of the
pipeline logic, not model evaluation:

- The LLM and the NLI model are replaced by fakes, and the embedding
  model by a small deterministic function. No API key, network or
  model download is needed.
- ChromaDB is real, running in a temporary folder, so retrieval tests
  do real similarity search.
- They cover the API (auth, validation, upload), the input guard, the
  planner, chunking and retrieval (BM25, rank fusion, the cutoff), the
  scoring rules, and the graph's paths: first-time pass, retry and
  recovery, exhausted retries, no-answer, provider failure and empty
  index. They also cover the trace reducer and that concurrent runs
  keep separate metrics.

How well the real models perform is measured separately, in
[Evaluation](#evaluation). A GitHub Actions workflow runs the tests
and the interface build on each push.

### Running with Docker

Needs Docker with Compose and a [Groq](https://console.groq.com) API key.

```bash
cp .env.example .env        # set AUTO_ANALYST_API_KEY and GROQ_API_KEY
docker compose up --build
```

Open http://localhost:8080, upload a file and ask a question.

- Two containers: the FastAPI backend, and nginx serving the web
  interface and forwarding `/api` to the backend.
- nginx adds the API key to each request, so the key is not sent to
  the browser.
- The embedding model and the two NLI models (about 1 GB) download on
  first use, so the first one or two answers take a couple of minutes.
- Uploads, the vector index, logs and models are kept in Docker
  volumes. `docker compose down -v` deletes them.

### Running without Docker

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env           # set AUTO_ANALYST_API_KEY and GROQ_API_KEY
uvicorn app.main:app --reload --port 8000
```

Startup takes 30-60 seconds while the embedding model loads.

---

## Interface

A web client in `web/` (React, TypeScript, Vite) for uploading files,
asking questions and reading the verification report and step timings
for each answer. It only calls the API above. See
[`web/README.md`](web/README.md) to run it in development mode.

---

## Limitations

- The evaluation sets are small and hand-written.
- The planner is a list of regular expressions. A whole-document
  question phrased in an unusual way is treated as a fact question.
- Follow-up questions: the chat history is sent to the LLM, but
  retrieval only uses the latest question.
- The quality and confidence scores use hand-chosen weights that have
  not been checked against answer correctness.
- Source triangulation measures similarity between files. It cannot
  tell when two files contradict each other.
- The input check is a short list of blocked phrases and is easy to
  get around.
- Only Groq has been run. Clients for OpenAI and Together exist in
  `app/llm/llm_factory.py` but are untested.
- The BM25 index and the rate limiter are held in memory, so the
  service is meant to run as a single process. It has not been load
  tested or deployed.
- No streaming, and no `.docx` support.
- The SQLite history is written but nothing reads it yet.

## Possible next steps

1. A larger evaluation set built from real questions and answers.
2. Rewrite follow-up questions using the chat history before retrieval.
3. Replace the regex planner with a small classification call.
4. Streaming responses and a LangGraph checkpointer for conversation
   history.

---

## License

[MIT](LICENSE)
