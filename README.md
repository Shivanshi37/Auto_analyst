# Auto-Analyst

A RAG system that doesn't just answer your question, it also tells you
how much to trust the answer.

Normal RAG chatbots give you a reply and you have no idea if it made
things up. This one runs the answer through a few checking steps
afterwards and returns scores along with it: how well it's grounded in
your documents, whether it looks like it hallucinated, and an overall
confidence number. You also get the full execution trace so you can see
what actually happened.

Built with FastAPI, ChromaDB and Groq. There's a React frontend and a
smaller Streamlit one.

---

## What it does

You upload some PDFs or text files. It splits them up, turns them into
embeddings and stores them in ChromaDB.

When you ask a question, it finds the 3 most relevant chunks, sends them
to the LLM with your question, and gets an answer back. Then instead of
just returning that, it runs a bunch of checks on it:

- **Critic** - looks at the answer itself. Is it long enough? Does it
  have a recommendation? Does it use vague hedging words?
- **Verifier** - splits the answer into sentences and asks an
  entailment (NLI) model whether the retrieved passages support each
  one
- **Hallucination detector** - looks for overconfident phrases like
  "guaranteed" or "studies show" that usually mean the model is bluffing
- **Source triangulation** - checks if the retrieved chunks actually
  agree with each other
- **Decision engine** - combines all of it into a confidence score and a
  trust level

If the checks fail badly it throws the answer away and runs the whole
thing again (up to 3 times).

---

## The pipeline

```
your question
    ↓
input guard        - clean it up, block injection attempts
planner            - figure out what type of question it is
retriever          - search ChromaDB for relevant chunks
context builder    - remove duplicates, trim to size
generator          - ask the LLM  ← this is the only LLM call
critic             - score the answer
verifier           - check claims against the documents
hallucination check
source triangulation
decision engine    - final confidence + trust level
    ↓
answer + scores + trace
```

Everything is under `app/` split into 8 numbered folders, one per step.

### Orchestration

The steps are run in order by a hand-written loop in
`app/layer6_orchestrator/orchestrator.py`. When the answer is rejected
it retrieves more chunks and tries again, up to three retries.

---

## Tech stack

- **Backend** - FastAPI + Uvicorn
- **LLM** - Groq (`openai/gpt-oss-120b`; set `GROQ_MODEL` to any model
  your key can use). OpenAI and Together are
  also wired up if you want to switch
- **Embeddings** - sentence-transformers, `all-MiniLM-L6-v2`, runs on CPU
- **Verifier** - DeBERTa-v3 NLI model (DocNLI), runs on CPU
- **Vector DB** - ChromaDB, stored locally in `data/vector_index`
- **Storage** - SQLite for query history, JSON files for traces
- **Frontend** - React + TypeScript + Vite (there's also a Streamlit one)
- **Python** - 3.10

---

## Setup

### Backend

```bash
python -m venv venv
venv\Scripts\activate          # mac/linux: source venv/bin/activate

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
`Application startup complete`.

### Add some documents

Nothing works until there's something in the vector store:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/upload ^
  -H "x-api-key: your-key" ^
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

The Streamlit one is `streamlit run Frontend/frontend_streamlit.py` if
you'd rather use that.

---

## API

Everything sits under `/api/v1` and needs an `x-api-key` header.

| Endpoint | What it does |
|---|---|
| `POST /api/v1/analyze` | Ask a question, run the pipeline |
| `POST /api/v1/upload` | Add a document to the vector store |
| `GET /api/v1/health` | Health check |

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
`permissive` don't, so they're faster.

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

Cut down a bit, but these are real numbers from an actual run:

```json
{
  "status": "completed",
  "processing_time_seconds": 6.149,
  "pipeline_result": {
    "status": "success",
    "final_decision": {
      "approved": true,
      "trust_level": "high_trust",
      "generated_response": "## Summary\nThe main topics include...",
      "recommendation": "Response passed all major verification checks with high confidence.",
      "decision_breakdown": {
        "quality_score": 0.7,
        "verification_score": 0.83,
        "hallucination_ratio": 0.0,
        "triangulation_score": 1.0
      },
      "verification_summary": {
        "verified_claims": ["..."],
        "unverified_claims": []
      },
      "source_summary": { "agreement_score": 1.0, "conflict_score": 0.0 }
    },
    "confidence_result": {
      "confidence_score": 0.88,
      "confidence_level": "high",
      "reliability_grade": "B"
    },
    "metrics_result": {
      "execution_time_seconds": 5.935,
      "retry_count": 1
    },
    "execution_trace": ["planning_completed", "retrieval_completed", "..."]
  }
}
```

Took about 1.7 seconds normally, around 6 with a retry, when this
example was recorded (before retries widened retrieval).

---

## What the scores actually mean

Worth being clear about this because the names sound fancier than what's
going on underneath.

**verification_score** - the answer is split into sentences. Each one
is checked against the retrieved passages most similar to it by an NLI
model, which says whether the passage entails the sentence. Entailment
of 0.5 or more counts as verified. On the labelled set in `eval/` this
is 95% accurate, against 42% for the word-overlap check it replaced
(still available with `VERIFIER=overlap`). See `eval/README.md`.

**hallucination severity** - keyword search for phrases models use when
they're making things up ("guaranteed", "studies show", "everyone
knows").

**agreement_score** - groups the retrieved chunks by the file they came
from, embeds each file's text and compares the files with cosine
similarity. It needs at least two different files. With one file it is
`null` and is left out of the confidence score, not counted as 100%.

**confidence_score** - weighted average of quality, verification,
hallucination, source agreement, retrieval similarity and the
verification mode's pass/fail. Calculated once; the approval decision
uses the same number. Components that could not be measured are dropped
and the other weights rescaled.

The response also includes `retrieved_sources`: each chunk used, with
its file name and similarity score.

None of these use a second LLM call. The NLI model runs locally on CPU
and adds about 7 seconds for a 13-sentence answer.

### Two ways of retrieving

The planner looks at the question first. A question about a fact
("how long do refunds take?") uses similarity search. A question about
a whole document ("summarise this paper", "what is in the pdf?") cannot
be answered that way, because no passage resembles the question, so it
gets chunks sampled from across one document: the opening, the end and
evenly spaced chunks in between, with the reference list skipped. The
document is the one that matches the question, or the most recently
uploaded one if the question only says "this paper".

---

## Stuff that's not great yet

Being honest about the rough edges:

- **The verifier is measured on a small hand-written set** (60 claims),
  not on real answers. It misses supported claims that need a step of
  inference.
- **Retrieval has not been measured.** There is no test set that says
  how often the right chunk is found.
- **Whole-document retrieval samples chunks**, so a summary of a long
  document can miss sections.
- **A "could not find" answer still gets a score** (0% verification,
  grade F), which reads oddly.
- **Chunks don't overlap**, so a fact split across a boundary gets cut
  in half.
- **No minimum relevance cutoff**, so it uses the top chunks even if
  none of them are related. The similarity score is now returned and
  feeds the confidence score, but a cutoff needs an evaluation set to
  pick the value.
- **Follow-up retrieval is naive.** History reaches the LLM, but the
  vector search only sees the latest question.
- **Agreement between sources is embedding similarity.** It can show
  two files say similar things; it cannot detect a contradiction, so
  no conflict score is reported.
- **No `.docx` support.**
- **No streaming**, the response comes back in one go.
- **Rate limiting is in memory**, per process.
- **Some unused modules are still in the tree** (`state_manager.py`,
  `retry_loop.py`, `task_prioritizer.py`, `prompt_templates.py`).

---

## Tests

```bash
pytest
```

78 tests, about 5 seconds. They never call an LLM or download a model:
the embedding model is swapped for a small deterministic one (so
ChromaDB still does real similarity search), and the LLM and the NLI
model are fakes. Everything runs in a temp folder.

---

## Project layout

```
app/
  main.py                  FastAPI app
  layer1_input_guard/      validation + blocking bad input
  layer2_planner/          works out the query type
  layer3_rag/              embeddings, ChromaDB, retrieval, generation
  layer4_critic/           scores the answer
  layer5_verification/     verification, hallucination, triangulation
  layer6_orchestrator/     runs the whole pipeline, handles retries
  layer7_decision/         confidence + final decision
  layer8_observability/    logging, metrics, SQLite, traces
  llm/                     provider switching
  service/                 document upload + text extraction

edge/                      API routes, auth, rate limiting
tests/                     pytest suite
eval/                      verifier evaluation (labelled claims + script)
data/uploads/              uploaded files
data/vector_index/         ChromaDB
logs/                      JSON logs + traces + SQLite
web/                       React frontend
Frontend/                  Streamlit frontend
docs/                      detailed docs
```

There's more detailed documentation in [`docs/`](docs/) if you want the
full breakdown of each layer, the API, or how requests flow through.

---

## Todo

1. Add labelled sentences from real answers to the verifier set
2. Build a retrieval evaluation set (Hit Rate@K), then add chunk
   overlap and a relevance cutoff and measure the difference
3. Remove the unused modules
4. Docker
