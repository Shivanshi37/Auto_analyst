"""
keyword_search.py

BM25 keyword ranking, used next to vector search.

Embedding search finds passages that mean the same as the question
but is weak on exact terms: names, acronyms, model numbers ("RC3TF",
"c3.8xlarge"). BM25 scores a chunk by the question's words it
contains, weighting rare words more, so it finds those.

`reciprocal_rank_fusion` merges the two rankings without needing
their scores to be on the same scale.
"""

import math
import re
from collections import Counter
from typing import Dict, List, Sequence

TOKEN = re.compile(r"[a-z0-9]+(?:\.[0-9]+)?")

# Words too common to help ranking.
STOPWORDS = frozenset(
    "a an and are as at be by did do does for from how in is it of on "
    "or that the their them they this to was were what when where "
    "which who why with".split()
)


def tokenize(text: str) -> List[str]:
    """Lower-case words and numbers, without stopwords."""

    return [
        token
        for token in TOKEN.findall(text.lower())
        if token not in STOPWORDS
    ]


class BM25Index:
    """Okapi BM25 over a fixed list of chunks."""

    def __init__(
        self,
        documents: Sequence[str],
        k1: float = 1.5,
        b: float = 0.75
    ):

        self.k1 = k1
        self.b = b

        self.term_counts = [
            Counter(tokenize(document)) for document in documents
        ]

        self.lengths = [
            sum(counts.values()) for counts in self.term_counts
        ]

        self.average_length = (
            sum(self.lengths) / len(self.lengths)
            if self.lengths
            else 0.0
        )

        document_frequency: Counter = Counter()

        for counts in self.term_counts:
            document_frequency.update(counts.keys())

        total = len(documents)

        self.idf: Dict[str, float] = {
            term: math.log(
                1 + (total - frequency + 0.5) / (frequency + 0.5)
            )
            for term, frequency in document_frequency.items()
        }

    def scores(self, query: str) -> List[float]:
        """BM25 score of every chunk for the query."""

        terms = [
            term for term in tokenize(query) if term in self.idf
        ]

        scores = []

        for counts, length in zip(self.term_counts, self.lengths):

            score = 0.0

            for term in terms:

                frequency = counts.get(term, 0)

                if not frequency:
                    continue

                norm = self.k1 * (
                    1 - self.b
                    + self.b * length / (self.average_length or 1.0)
                )

                score += self.idf[term] * (
                    frequency * (self.k1 + 1) / (frequency + norm)
                )

            scores.append(score)

        return scores

    def rank(self, query: str, limit: int) -> List[int]:
        """Indexes of the best chunks, best first; zero scores left out."""

        scores = self.scores(query)

        order = sorted(
            range(len(scores)),
            key=lambda index: -scores[index]
        )

        return [index for index in order[:limit] if scores[index] > 0]


def reciprocal_rank_fusion(
    rankings: Sequence[Sequence[int]],
    k: int = 60
) -> List[int]:
    """
    Merge rankings. An item scores 1 / (k + rank) in each ranking it
    appears in; items are returned by total score, best first.
    """

    totals: Dict[int, float] = {}

    for ranking in rankings:

        for position, item in enumerate(ranking, start=1):

            totals[item] = totals.get(item, 0.0) + 1.0 / (k + position)

    return sorted(totals, key=lambda item: -totals[item])
