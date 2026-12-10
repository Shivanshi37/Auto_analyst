"""
nli.py

Natural-language-inference (entailment) model used to check whether a
retrieved passage supports a sentence of the answer.

An NLI model reads a premise (the passage) and a hypothesis (the claim)
and returns three probabilities:

    entailment     the passage says this
    contradiction  the passage says the opposite
    neutral        the passage does not say either way

Unlike word matching, it recognises a paraphrase as supported and a
sentence that reuses the passage's words but changes the facts as
unsupported.
"""

import logging
import os
from functools import lru_cache
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# Trained on DocNLI as well as MNLI/FEVER, so it accepts a whole
# paragraph as the premise. Models trained only on single-sentence
# premises (for example cross-encoder/nli-deberta-v3-small) answer
# "neutral" for a paragraph even when one of its sentences states the
# claim word for word; eval/verifier_eval.py measures the difference.
# It has two labels: entailment / not_entailment.
NLI_MODEL_NAME = os.getenv(
    "NLI_MODEL",
    "MoritzLaurer/DeBERTa-v3-base-mnli-fever-docnli-ling-2c"
)


# Note: 8-bit dynamic quantization was tried to speed this up on CPU.
# It dropped accuracy on eval/verifier_claims.json from 0.95 to 0.50
# with no speed gain, so the model runs at full precision.


class NLIModel:
    """Wrapper around a sentence-transformers CrossEncoder NLI model."""

    def __init__(self, model_name: Optional[str] = None):

        model_name = model_name or NLI_MODEL_NAME

        from sentence_transformers import CrossEncoder

        logger.info("Loading NLI model: %s", model_name)

        self.model = CrossEncoder(
            model_name,
            device="cpu",
            max_length=512
        )

        # The label order differs between NLI models, so read it
        # from the model instead of assuming it.
        id2label = self.model.model.config.id2label

        self.label_index: Dict[str, int] = {
            label.lower(): int(index)
            for index, label in id2label.items()
        }

    def score(
        self,
        pairs: List[Tuple[str, str]]
    ) -> List[Dict[str, float]]:
        """
        Score (premise, hypothesis) pairs.

        Returns one dict per pair:
            {"entailment": p, "contradiction": p, "neutral": p}
        """

        if not pairs:
            return []

        probabilities = self.model.predict(
            pairs,
            apply_softmax=True,
            batch_size=8,
            show_progress_bar=False
        )

        return [
            {
                label: float(row[index])
                for label, index in self.label_index.items()
            }
            for row in probabilities
        ]


@lru_cache(maxsize=4)
def _load(model_name: str) -> NLIModel:

    return NLIModel(model_name)


def get_nli_model(model_name: Optional[str] = None) -> NLIModel:
    """
    Return the shared NLI model with that name, loaded on first use.
    No name means the main model (NLI_MODEL).
    """

    return _load(model_name or NLI_MODEL_NAME)


# Lets tests swap the model class and start from an empty cache.
get_nli_model.cache_clear = _load.cache_clear
