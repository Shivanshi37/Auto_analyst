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
| **DocNLI model, whole passage (used by the app)** | **0.95** | **1.00** | **0.91** | **0.95** |

Small NLI model: `cross-encoder/nli-deberta-v3-small`.
DocNLI model: `MoritzLaurer/DeBERTa-v3-base-mnli-fever-docnli-ling-2c`.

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
- Checking each claim against its most similar passage first, and the
  next two only if it is still unverified, cut verification of a
  13-sentence answer from about 30 s to about 7 s on a 12-core CPU
  with the same results.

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
