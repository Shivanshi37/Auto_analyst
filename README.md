# Auto-Analyst

A RAG system that doesn't just answer your question, it also tells you
how much to trust the answer.

Normal RAG chatbots give you a reply and you have no idea if it made
things up. This one runs the answer through a few checking steps
afterwards and returns scores along with it: how well it's grounded in
your documents, whether it looks like it hallucinated, and an overall
confidence number. You also get the full execution trace so you can see
what actually happened.

Built with FastAPI, LangGraph, ChromaDB and Groq, with a React frontend.

---

## What it does

You upload some PDFs or text files. It splits them up, turns them into
embeddings and stores them in ChromaDB.

When you ask a question, it retrieves chunks (the most similar ones
for a fact question, or chunks from across one document for a
"summarise this paper" kind of question), sends them to the LLM with
your question, and gets an answer back. Then instead of just returning
that, it runs a bunch of checks on it:

- **Critic** - looks at the answer itself. Is it long enough? Does it
  have a recommendation? Does it use vague hedging words?
- **Verifier** - splits the answer into sentences and asks an
  entailment (NLI) model whether the retrieved passages support each
  one
- **Hallucination detector** - turns the verifier's counts into a
  ratio of unsupported sentences, and flags overconfident phrases like
  "guaranteed" or "studies show"
- **Source triangulation** - when the chunks come from more than one
  file, checks whether the files say similar things
- **Decision engine** - combines all of it into a confidence score and a
  trust level

If the checks fail it tries again with more chunks (up to 3 retries).
If the model honestly says the documents don't cover the question,
that is returned as "no answer" and nothing is scored.

---

## The pipeline

```
your question
    ↓
input guard        - clean it up, block injection attempts
planner            - passage search or whole-document retrieval (regex rules)
retriever          - vector search + BM25 keyword search, merged
context builder    - remove duplicates, trim to size
generator          - ask the LLM  ← this is the only LLM call
critic             - rule-based checks on the answer text
verifier           - NLI model checks each sentence against the chunks
hallucination check
source triangulation
decision engine    - final confidence + trust level
    ↓
answer + scores + trace
```

Only two steps do heavy work: the generator (one LLM call, about 2
seconds) and the verifier (two local NLI models, see "Speed" below). The
rest are rules and arithmetic and take milliseconds.

Everything is under `app/` split into 8 numbered folders.

### Orchestration (LangGraph)

The steps are wired together as a LangGraph state graph in
`app/layer6_orchestrator/orchestrator.py`. Each step is a node
that reads a shared state and returns the fields it changed; the
retry is a conditional edge that loops back to retrieval.

```mermaid
graph TD;
    START([start]) --> plan --> retrieve
    retrieve -. nothing indexed .-> END([end])
    retrieve --> generate
    generate -. LLM provider failed .-> END
    generate --> critique
    critique -. answer is "not in the documents" .-> no_answer --> END
    critique --> verify --> assess
    assess -. retry wanted, attempts left .-> widen_search
    widen_search --> retrieve
    assess --> decide --> END
```

Some nodes group several of the steps above: `critique` is the critic
plus the quality score, `verify` is the verifier, hallucination check
and triangulation, `assess` applies the verification mode and
computes confidence.

Not used yet: a checkpointer (the frontend still sends the chat
history with every request) and streaming of node events.

---

## Tech stack

- **Backend** - FastAPI + Uvicorn
- **Orchestration** - LangGraph (state graph with a conditional retry loop)
- **LLM** - Groq (`openai/gpt-oss-120b`; set `GROQ_MODEL` to any model
  your key can use). OpenAI and Together clients exist in
  `app/llm/llm_factory.py` but have not been run; switching means
  changing `Orchestrator(provider="groq")` in `edge/gateway.py`
- **Embeddings** - sentence-transformers, `all-MiniLM-L6-v2`, runs on CPU
- **Verifier** - two DeBERTa-v3 NLI models (DocNLI, small and base),
  on CPU
- **Retrieval** - ChromaDB vector search fused with BM25 keyword search
- **Vector DB** - ChromaDB, stored locally in `data/vector_index`
- **Storage** - SQLite for query history, JSON files for traces
- **Frontend** - React + TypeScript + Vite
- **Python** - 3.10
- **Containers** - Docker Compose (backend + nginx)

---

## Run with Docker

The quickest way to run everything. Needs Docker with Compose.

```bash
cp .env.example .env        # then set AUTO_ANALYST_API_KEY and GROQ_API_KEY
docker compose up --build
```

Open http://localhost:8080.

- **Two containers.** `backend` is the FastAPI app (`Dockerfile`).
  `web` is nginx serving the built React app and passing `/api` to the
  backend (`web/Dockerfile`, `web/nginx.conf.template`). Only the web
  port is published.
- **The API key stays on the server.** nginx adds the `x-api-key`
  header, so the key is not in the JavaScript and the UI does not ask
  for one.
- **The first questions are slow.** The embedding model and the two
  NLI models (about 1 GB) download on first use into a volume. Expect
  one or two answers to take a couple of minutes, once; after that
  verification takes a few seconds.
- **Data is kept in volumes**: uploads, the vector index, logs and the
  models. `docker compose down` keeps them; `docker compose down -v`
  deletes them.
- **Size.** The backend image is about 2.3 GB, mostly PyTorch (CPU
  build) and its dependencies.

To run without Docker, follow the setup below.

---

## Setup

### Backend

```bash
python -m venv .venv
source .venv/bin/activate      # windows: .venv\Scripts\activate

pip install -r requirements.txt
```

Copy `.env.example` to `.env` and fill it in:

```ini
AUTO_ANALYST_API_KEY=any-secret-string-you-want
GROQ_API_KEY=your_groq_key
GROQ_MODEL=openai/gpt-oss-120b
```

`.env` is in `.gitignore`. Never commit it.

Then run it:

```bash
uvicorn app.main:app --reload --port 8000
```

**It takes 30-60 seconds to start.** The embedding model loads before
the server comes up, so it looks frozen for a while. Wait for
`Application startup complete`. The first question also downloads the
two NLI models (about 1.3 GB together) once.

### Add some documents

Nothing works until there's something in the vector store:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/upload \
  -H "x-api-key: your-key" \
  -F "file=@somefile.pdf"
```

Only `.pdf` and `.txt` are accepted (max 20 MB); anything else gets a
`415`. Uploading a file with the same name again replaces its chunks.

### Frontend

```bash
cd web
npm install
cp .env.example .env       # put your API key in it
npm run dev
```

Opens on http://localhost:5173

---

## API

Everything sits under `/api/v1` and needs an `x-api-key` header.

| Endpoint | What it does |
|---|---|
| `POST /api/v1/analyze` | Ask a question, run the pipeline |
| `POST /api/v1/upload` | Add a document to the vector store |
| `GET /api/v1/health` | Health check |
| `GET /api/v1/ready` | Readiness check |

Swagger docs are at http://127.0.0.1:8000/docs once it's running.

### Asking a question

```json
{
  "query": "What are the main topics in the documents?",
  "verification_mode": "hard",
  "messages": []
}
```

`query` has to be between 3 and 1000 characters.

`verification_mode` is one of `strict`, `hard`, `balanced`, `soft`,
`permissive`, and defaults to `hard`. Each mode sets the minimum
verification score (from 0.90 for strict down to 0.25 for permissive).
`strict`, `hard` and `balanced` retry when the answer fails; `soft` and
`permissive` don't, so they're faster. `hard` allows no unverified
sentence at all, so one false rejection by the verifier costs a retry;
`balanced` is the practical choice for long answers.

`messages` is the earlier conversation (`user` / `assistant` turns). The
last 6 are sent to the LLM so follow-up questions work. Retrieval still
searches with the current question only.

### What a retry does

A retry is not the same request again. Each attempt retrieves more
chunks (3, then 5, 7, 9), so the model sees more context. If the answer
still fails after the last attempt it is returned anyway with
`approved: false`, rather than returning nothing. An honest "I could not
find sufficient information" answer is never retried and is not scored
(it is returned with `final_status: "no_answer"` and no trust scores), and an LLM
provider failure fails the request once instead of being scored as an
answer.

---

## Example response

Cut down, but these are real numbers from a run on 8 Dec 2026
("What is retrieval-augmented generation?", `balanced` mode):

```json
{
  "status": "completed",
  "processing_time_seconds": 15.797,
  "pipeline_result": {
    "status": "success",
    "retrieval_strategy": "passage_search",
    "final_decision": {
      "approved": true,
      "trust_level": "high_trust",
      "generated_response": "## Summary\n- Retrieval-augmented generation (RAG) is...",
      "recommendation": "Response passed all major verification checks with high confidence.",
      "decision_breakdown": {
        "quality_score": 0.69,
        "verification_score": 1.0,
        "hallucination_ratio": 0.0,
        "triangulation_score": null
      },
      "verification_summary": {
        "verified_claims": ["... 10 sentences ..."],
        "partially_verified_claims": [],
        "unverified_claims": []
      },
      "source_summary": { "agreement_score": null, "conflict_score": null }
    },
    "confidence_result": {
      "confidence_score": 0.87,
      "confidence_level": "high",
      "reliability_grade": "B",
      "excluded_components": ["source_agreement"]
    },
    "metrics_result": {
      "execution_time_seconds": 15.776,
      "retry_count": 0,
      "step_timings": {
        "generation": { "duration_seconds": 1.878, "runs": 1 },
        "verification": { "duration_seconds": 13.829, "runs": 1 }
      }
    },
    "retrieved_sources": [
      { "source": "Rag.pdf", "chunk_number": 83, "score": 0.6432, "text": "..." }
    ],
    "execution_trace": ["planning_completed", "retrieval_completed", "..."]
  }
}
```

`agreement_score` is `null` because all chunks came from one file.

When the documents don't cover the question, `final_decision` has
`"final_status": "no_answer"`, no `approved` field and `null` scores,
and the verification steps are skipped.

---

## What the scores actually mean

Worth being clear about this because the names sound fancier than what's
going on underneath.

**verification_score** - the answer is split into sentences. Each one
is checked against the retrieved passages most similar to it by an NLI
model, which says whether the passage entails the sentence. A short
window of sentences is tried first, then whole chunks for sentences
the window did not confirm. A small model checks every sentence; a
larger one is only asked about sentences the small one did not
confirm. Entailment of 0.5 or more counts as verified. On the labelled
set in `eval/` this is 97% accurate, against 42% for the word-overlap
check it replaced
(still available with `VERIFIER=overlap`). See `eval/README.md`.

**hallucination_ratio** - the share of the answer's sentences the
verifier could not support. The severity label also takes into account
a keyword search for phrases models use when they're making things up
("guaranteed", "studies show", "everyone knows").

**agreement_score** - groups the retrieved chunks by the file they came
from, embeds each file's text and compares the files with cosine
similarity. It needs at least two different files. With one file, or
files about unrelated topics, it is `null` and is left out of the
confidence score, not counted as 100%.

**confidence_score** - weighted average of quality, verification,
hallucination, source agreement, retrieval similarity and the
verification mode's pass/fail. Calculated once; the approval decision
uses the same number. Components that could not be measured are dropped
and the other weights rescaled. The weights are hand-chosen and have
not been checked against answer correctness.

The response also includes `retrieved_sources`: each chunk used, with
its file name and similarity score.

None of these use a second LLM call.

### Speed

The NLI models run locally on CPU and are the slow part after the LLM
call. Measured on a 6-core desktop CPU (8 Dec 2026):

| Answer | Verification before | Now |
|---|---|---|
| 10-11 sentences (a fact question) | 14 s | 5.5-7.7 s |
| 12 sentences (a summary) | 17 s | 3.0-4.4 s |
| 17 sentences (a long summary) | 22-30 s | 5.1 s |

"Before" is the base model alone. "Now" is the small model first (about
50 ms per check, against 120 ms), with the base model only for
sentences the small one did not confirm. The gain is largest when most
sentences are supported, which is the normal case.

Two things that were tried and did not help: ONNX Runtime was not
reliably faster than PyTorch on this CPU, and 8-bit quantization (both
PyTorch and ONNX) changed the model's outputs too much to use.

A retry repeats verification. The step timings in the response add up
across retries, so they account for the whole request. A question the
documents are not about is answered in about 0.1 s, with no LLM call.

### Two ways of retrieving

The planner looks at the question first.

**A question about a fact** ("how long do refunds take?") uses passage
search:

1. Vector search finds chunks that mean the same as the question.
2. If even the best one is below 0.25 cosine similarity, nothing is
   about the question, and the answer is "not in the documents"
   without calling the LLM.
3. BM25 keyword search finds chunks containing the question's exact
   terms, which embeddings are weak at (names, acronyms, numbers).
4. Chunks that are reference lists are dropped.
5. The two rankings are merged with reciprocal rank fusion.

Documents are split into 1000-character chunks that overlap by 200.

Measured on 45 hand-written questions over three papers
(`eval/retrieval_eval.py`, details in `eval/README.md`):

| | Hit@1 | Hit@3 | Hit@5 |
|---|---|---|---|
| Before (vector search only, no overlap) | 0.40 | 0.67 | 0.76 |
| Now | 0.60 | 0.82 | 0.84 |

All 10 off-topic questions in the set now get no chunks; before, each
got three unrelated ones. One of the 45 answerable questions is also
blocked by the cutoff.

**A question about a whole document** ("summarise this paper", "what
is in the pdf?") cannot be answered by passage search, because no
passage resembles the question, so it gets chunks sampled from across
one document: the opening, the end and evenly spaced chunks in
between, with the reference list skipped. The document is the one that
matches the question, or the most recently uploaded one if the
question only says "this paper".

The planner is a list of regular expressions, not a model. A
whole-document question phrased in a way the list does not cover falls
back to passage search.

---

## Stuff that's not great yet

Being honest about the rough edges:

- **Both evaluation sets are small and hand-written** (60 claims, 45
  questions), not samples of real use. With 45 questions one question
  is 2 points, so small differences between settings are noise.
- **Retrieval still misses about 1 question in 6** in the top 5.
  Some misses are PDF extraction artefacts ("RC 3TF" in the text does
  not match "RC3TF" in the question).
- **The keyword index is in memory** and rebuilt when documents
  change. Fine for a few thousand chunks, not beyond.
- **Verification still takes 3-8 s** on CPU, and `hard` mode can
  double it with a retry.
- **The planner is regex rules**, so an unusual phrasing of a
  whole-document question is missed.
- **The quality score, confidence score and grade are hand-weighted
  rules.** Nothing shows they track answer correctness.
- **Whole-document retrieval samples chunks**, so a summary of a long
  document can miss sections.
- **Follow-up retrieval is naive.** History reaches the LLM, but the
  vector search only sees the latest question.
- **Agreement between sources is embedding similarity.** It can show
  two files say similar things; it cannot detect a contradiction, so
  no conflict score is reported.
- **No `.docx` support.**
- **No streaming**, the response comes back in one go, and no
  LangGraph checkpointer: the client sends the chat history each time.
- **OpenAI and Together clients are untested.**
- **The SQLite history is write-only.** Nothing reads it back.
- **Rate limiting is in memory**, per process.

---

## Tests

```bash
pytest
```

87 tests, about 5 seconds. They never call an LLM or download a model:
the embedding model is swapped for a small deterministic one (so
ChromaDB still does real similarity search), and the LLM and the NLI
model are fakes. Everything runs in a temp folder.

---

## Project layout

```
app/
  main.py                  FastAPI app
  layer1_input_guard/      validation + blocking bad input
  layer2_planner/          picks the retrieval strategy
  layer3_rag/              embeddings, ChromaDB, retrieval, generation
  layer4_critic/           rule-based critique + quality score
  layer5_verification/     verification, hallucination, triangulation
  layer6_orchestrator/     runs the whole pipeline, handles retries (LangGraph)
  layer7_decision/         confidence, final decision, no-answer result
  layer8_observability/    logging, metrics, SQLite, traces
  llm/                     provider switching
  service/                 document upload + text extraction
  utlis/                   text splitter

edge/                      API routes, auth, rate limiting
tests/                     pytest suite
eval/                      retrieval and verifier evaluation (sets + scripts)
data/uploads/              uploaded files
data/vector_index/         ChromaDB
logs/                      JSON logs + traces + SQLite
web/                       React frontend (see web/README.md)
Dockerfile                 backend image
web/Dockerfile             frontend image (build, then nginx)
docker-compose.yml         runs both
```

---

## Todo

1. Larger evaluation sets taken from real questions and real answers
2. Replace the regex planner with a small LLM classification call
3. Rewrite follow-up questions using the chat history before searching
4. LangGraph checkpointer for conversation memory, and streaming
