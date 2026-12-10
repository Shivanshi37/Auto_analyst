"""
Compare the two claim-verification methods on labelled claims.

Each item in verifier_claims.json is a passage plus claims labelled
true (the passage supports the claim) or false (it does not).

A verifier's job is to catch unsupported claims, so the headline
numbers treat "unsupported" as the positive class:

    recall     of the unsupported claims, how many were caught
    precision  of the claims flagged, how many really were unsupported

A claim counts as accepted when the method returns "verified".

Run from the project root:

    python eval/verifier_eval.py
"""

import json
import time
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT))

from app.layer5_verification.verifier import VerificationAgent  # noqa: E402


def load_items():
    return json.loads(
        (Path(__file__).parent / "verifier_claims.json").read_text()
    )


def report(name, predictions, labels):
    """predictions / labels: True means "supported"."""

    caught = sum(not p and not y for p, y in zip(predictions, labels))
    flagged = sum(not p for p in predictions)
    unsupported = sum(not y for y in labels)
    correct = sum(p == y for p, y in zip(predictions, labels))

    recall = caught / unsupported if unsupported else 0.0
    precision = caught / flagged if flagged else 0.0
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall else 0.0
    )

    print(
        f"{name:<28} accuracy {correct / len(labels):.2f}   "
        f"unsupported-claim recall {recall:.2f}   "
        f"precision {precision:.2f}   F1 {f1:.2f}"
    )


SMALL = "cross-encoder/nli-deberta-v3-small"
DOCNLI = "MoritzLaurer/DeBERTa-v3-base-mnli-fever-docnli-ling-2c"
SMALL_DOCNLI = "MoritzLaurer/DeBERTa-v3-small-mnli-fever-docnli-ling-2c"

# (label, model, premise). The last row is what the application uses.
CONFIGURATIONS = [
    ("small NLI, whole passage", SMALL, "passage"),
    ("small NLI, per sentence", SMALL, "sentence"),
    ("DocNLI, per sentence", DOCNLI, "sentence"),
    ("DocNLI, 3-sentence window", DOCNLI, "window"),
    ("DocNLI, whole passage", DOCNLI, "passage"),
    ("DocNLI, window then passage", DOCNLI, "hybrid"),
    ("small DocNLI, window then passage", SMALL_DOCNLI, "hybrid"),
    # model None = the application default: the small model first,
    # the main model for claims the small one did not confirm.
    ("small DocNLI, then DocNLI (app)", None, "hybrid"),
]

THRESHOLD = VerificationAgent.NLI_VERIFIED_THRESHOLD


def main():
    items = load_items()

    labels = [label for item in items for _, label in item["claims"]]
    claims = [claim for item in items for claim, _ in item["claims"]]

    print(
        f"{len(labels)} claims: {sum(labels)} supported, "
        f"{len(labels) - sum(labels)} unsupported\n"
    )

    report(
        "word overlap (>= 70%)",
        [
            VerificationAgent._verify_claim(
                claim=claim, context=item["passage"].lower()
            ) == "verified"
            for item in items
            for claim, _ in item["claims"]
        ],
        labels,
    )

    for name, model_name, premise in CONFIGURATIONS:

        scores = []

        started = time.time()

        for item in items:
            scores += VerificationAgent._nli_scores(
                claims=[claim for claim, _ in item["claims"]],
                chunks=[item["passage"]],
                premise=premise,
                model_name=model_name,
            )[0]

        report(name, [score >= THRESHOLD for score in scores], labels)

        print(f"    {time.time() - started:.1f} s")

    print(f"\nMistakes of the app configuration at {THRESHOLD}:")

    for claim, score, label in zip(claims, scores, labels):
        if (score >= THRESHOLD) != label:
            kind = "missed" if label else "wrongly accepted"
            print(f"  {kind:<17} {score:.2f}  {claim}")


if __name__ == "__main__":
    main()
