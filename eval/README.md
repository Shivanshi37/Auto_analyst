# Evaluation

Two measurements: how often retrieval finds the right chunk, and how
well the verifier tells supported claims from unsupported ones. Both
sets are small and were written by hand, so they show which setting is
better, not how the system performs on your documents.

# Verifier evaluation

`verifier_eval.py` compares ways of deciding whether a passage supports
a claim, on the labelled claims in `verifier_claims.json`.

```bash
python eval/verifier_eval.py
```

## The data

10 passages with 6 claims each (60 claims: 30 supported, 30 not).
For every passage:

- supported: one near-verbatim sentence and two paraphrases;
- unsupported: one sentence that reuses the passage's wording but
  changes a fact (14 days -> 30 days), one plausible statement the
  passage never makes, and one contradiction.

The set is deliberately hard for word matching. It was written by hand
for this comparison; it is not a sample of real model answers, so the
numbers show which method is better, not how the system performs on
your documents. Adding labelled sentences from real answers is the next
step.

## Results (2026-12-08, CPU)

A claim is accepted when the method returns "verified". "Unsupported"
is the positive class: recall is the share of unsupported claims that
were caught.

| Method | Accuracy | Unsupported-claim recall | Precision | F1 |
|---|---|---|---|---|
| Word overlap >= 70% (the original verifier) | 0.42 | 0.50 | 0.43 | 0.46 |
| Small NLI model, whole passage as premise | 0.58 | 1.00 | 0.55 | 0.71 |
| Small NLI model, one sentence as premise | 0.87 | 1.00 | 0.79 | 0.88 |
| DocNLI model, one sentence as premise | 0.90 | 1.00 | 0.83 | 0.91 |
| DocNLI model, 3-sentence window as premise | 0.95 | 1.00 | 0.91 | 0.95 |
| DocNLI model, whole passage as premise | 0.95 | 1.00 | 0.91 | 0.95 |
| DocNLI model, window first, then whole passage | 0.95 | 1.00 | 0.91 | 0.95 |
| Small DocNLI model, window first, then whole passage | 0.92 | 1.00 | 0.86 | 0.92 |
| **Small DocNLI model, then DocNLI for what it did not confirm (used by the app)** | **0.97** | **1.00** | **0.94** | **0.97** |

Small NLI model: `cross-encoder/nli-deberta-v3-small`.
DocNLI model: `MoritzLaurer/DeBERTa-v3-base-mnli-fever-docnli-ling-2c`.
Small DocNLI model: `MoritzLaurer/DeBERTa-v3-small-mnli-fever-docnli-ling-2c`.

## What was learned

- Word overlap is worse than a coin flip here: it accepts sentences
  that copy the wording with a changed number, and rejects paraphrases.
- An NLI model trained on single-sentence premises answers "neutral"
  for a paragraph even when one sentence states the claim word for
  word. Splitting the passage into sentences fixes most of that.
- A model trained on document-length premises does best with the
  passage left whole, because some claims need two sentences together.
- The three remaining misses are supported claims that need a step of
  inference ("three epochs" -> "saw the data three times").
- 8-bit dynamic quantization was tried for speed. Accuracy fell to
  0.50 with no speed gain, so it is not used.
- Each check costs about 0.25-0.45 s on a 12-core laptop CPU, so the
  number of checks decides the speed. A claim is checked against its
  most similar premise first and against further premises only if it
  is still unverified. A 17-sentence answer needs about 35 checks and
  takes 22-30 s; a 3-sentence answer takes about 4 s.

## Speed, and a limit of this set (8 Dec 2026)

Checking each sentence against whole chunks took 32 s for an 18-sentence
summary on CPU. The application now checks a 3-sentence window first and
uses whole chunks only for sentences the window did not confirm
(`NLI_PREMISE=hybrid`, the default). Accuracy on this set is unchanged
(0.95); the same summary question takes 17-22 s end to end.

A window alone (`NLI_PREMISE=window`) also scores 0.95 here but is worse
on real answers: it rejected true sentences whose evidence is spread
over more than three sentences. This set did not show that, because its
passages are short. It needs sentences from real answers over long
documents before it can be trusted for that kind of choice.

Known false rejection: "a group of nineteen students, guided by a
professor, built the CTF" is true of the CISSE paper but is sometimes
rejected (the paper says "the nineteen of us" and "our professor").
In hard mode one such sentence causes three retries.


## Two models (8 Dec 2026)

The small DocNLI model takes about 50 ms per check against 120 ms for
the base model, and on this set it accepted no unsupported claim; its
mistakes are true claims it rejects. So the application asks the small
model about every claim and the base model only about claims the small
one did not confirm. A claim is verified if either model confirms it.

On real answers, where most sentences are supported, verification of a
17-sentence answer fell from 22-30 s to about 5 s.

Risk: accepting a claim when either model does means the pair can only
accept more than the base model alone. On this set that cost nothing
(unsupported-claim recall stayed 1.00), but the set has only 30
unsupported claims.

Also tried and rejected:

- `MoritzLaurer/MiniLM-L6-mnli-fever-docnli-ling-2c`: 28 ms per check
  but 0.73 accuracy, and it accepted 23% of the unsupported claims.
- ONNX Runtime for the base model: between 0.6x and 1.6x the speed of
  PyTorch across runs on this CPU, so no reliable gain.
- 8-bit quantization of the ONNX model: logits differed from the
  original by up to 3.9, which changes decisions.

# Retrieval evaluation

`retrieval_eval.py` measures how often retrieval returns the chunk that
answers a question.

```bash
python eval/retrieval_eval.py          # compare chunking and search methods
python eval/retrieval_eval.py --app    # the application's own ingestion + retriever
```

## The data

`retrieval_questions.json` has 45 answerable questions, 15 for each of
three papers, and 10 questions the papers cannot answer. Each
answerable question carries a short exact phrase from the paper. A
retrieved chunk counts as correct if it contains that phrase, so the
same questions work for any chunk size.

The questions are paraphrased, not copied from the text, but one person
wrote them after reading the passages, so they are easier than real
questions and share more words with the text than a stranger's would.
That favours keyword search in particular.

The papers' text is read from `eval/corpus/*.txt`, which is not in the
repository. To recreate it, extract the text of these three papers
with `DocumentProcessor.extract_text` into `Rag.txt`,
`XG boost research paper.txt` and `CISSE_v013_i01_p1.txt`:

- Gao et al., "Retrieval-Augmented Generation for Large Language
  Models: A Survey" (arXiv 2312.10997)
- Chen and Guestrin, "XGBoost: A Scalable Tree Boosting System" (2016)
- The RC3TF case study in the Journal of The Colloquium for
  Information Systems Security Education, vol. 13 no. 1 (2026)

## Results (2026-12-08)

Hit@K is the share of questions whose correct chunk is in the top K.
With 45 questions, one question is 0.02.

Chunking, vector search only:

| Chunking | Hit@1 | Hit@3 | Hit@5 | Reference list in top 3 |
|---|---|---|---|---|
| 1000 chars, no overlap (the original) | 0.40 | 0.67 | 0.76 | 38% of questions |
| 1000 chars, no overlap, reference chunks dropped | 0.40 | 0.73 | 0.80 | 0% |
| 1000 chars, overlap 200, reference chunks dropped | 0.53 | 0.80 | 0.80 | 0% |
| 700 chars, overlap 150, reference chunks dropped | 0.40 | 0.69 | 0.73 | 0% |
| 500 chars, overlap 100, reference chunks dropped | 0.42 | 0.69 | 0.71 | 0% |
| 350 chars, overlap 100, reference chunks dropped | 0.44 | 0.64 | 0.76 | 0% |

Search method, on 1000 chars with overlap 200:

| Search | Hit@1 | Hit@3 | Hit@5 | Time per question |
|---|---|---|---|---|
| Vector | 0.53 | 0.80 | 0.80 | under 1 ms |
| BM25 keyword | 0.62 | 0.82 | 0.87 | 1 ms |
| Vector + BM25, reciprocal rank fusion | 0.60 | 0.84 | 0.87 | 1 ms |
| Fusion + cross-encoder reranker | 0.67 | 0.80 | 0.87 | 1.2 s |

Relevance cutoff (similarity of the best chunk): the unanswerable
questions peak at 0.22, the answerable ones have a median of 0.57. A
cutoff of 0.25 blocks all 10 unanswerable questions.

The application (`--app`: real ingestion, ChromaDB, cutoff 0.25):

| | Hit@1 | Hit@3 | Hit@5 |
|---|---|---|---|
| Before | 0.40 | 0.67 | 0.76 |
| Now | 0.60 | 0.82 | 0.84 |

10 of 10 unanswerable questions get no chunks. 1 of 45 answerable
questions is also blocked by the cutoff. 33 ms per question.

## What was learned

- Reference lists were the largest single problem: a bibliography chunk
  was in the top 3 for 38% of questions.
- Overlap helped at 1000 characters. Smaller chunks did not help: they
  rank more precisely but split the context a question needs.
- Keyword search alone did as well as vector search on this set. That
  is partly the set's bias (see above), so the application uses both.
- The reranker moved more correct chunks to rank 1 but not into the top
  3, and cost 1.2 s per question, so it is not used.
- The differences between the top three search rows are one or two
  questions. Only the gap between "before" and "now" (7 to 9 questions)
  is large enough to rely on.
