"""
layer3a_retriever.py

Finds the chunks a question should be answered from.

Two strategies, chosen by the planner:

- `retrieve`: for a question about a fact. Vector search and BM25
  keyword search are merged with reciprocal rank fusion. Chunks that
  are reference lists are dropped, and if no chunk is similar enough
  to the question, nothing is returned.

- `retrieve_overview`: for a question about a whole document
  ("summarise this paper"). Chunks are sampled from across one
  document, with no similarity search.

The settings were chosen with eval/retrieval_eval.py.
"""

import logging
import re

from typing import List, Dict

from app.layer3_rag.embeddings import (
    get_embedding_model
)

from app.layer3_rag.keyword_search import (
    BM25Index,
    reciprocal_rank_fusion
)
from app.layer3_rag.vector_store import (
    ChromaVectorStore
)


# =====================================
# Logger
# =====================================
logger = logging.getLogger(__name__)


class Retriever:
    """
    Semantic retrieval system.

    Responsibilities:
    -----------------
    - generate query embeddings
    - perform vector search
    - retrieve relevant context
    """

    def __init__(
        self,
        embedding_model=None,
        vector_store=None
    ):
        """
        Initialize retriever dependencies.

        Dependency Injection Benefits:
        ------------------------------
        Allows:
        - shared embedding models
        - easier testing
        - modular architecture
        - configurable retrieval systems
        """

        # =====================================
        # Embedding Model
        # =====================================
        #
        # Use shared model if provided.
        #
        self.embedding_model = (
            embedding_model
            if embedding_model
            else get_embedding_model()
        )

        # =====================================
        # Vector Store
        # =====================================
        self.vector_store = (
            vector_store
            if vector_store
            else ChromaVectorStore()
        )

        # Keyword index, built on first use (see _keyword_search).
        self._keyword_signature = None
        self._keyword_chunks: List[Dict] = []
        self._keyword_index = None

    # Below this similarity to the question, no chunk is about it.
    # Chosen with eval/retrieval_eval.py: it blocked all ten
    # off-topic questions and lost no answerable one.
    MIN_RELEVANCE = 0.25

    # Chunks taken from each ranking before the two are merged.
    CANDIDATES = 20

    def retrieve(
        self,
        query: str,
        top_k: int = 3
    ) -> List[Dict]:
        """
        Find the chunks most likely to answer a question.

        1. Vector search: chunks that mean the same as the question.
        2. If even the best of them is below MIN_RELEVANCE, the
           documents are not about the question: return nothing.
        3. Keyword search (BM25): chunks that contain the question's
           exact terms, which embeddings are weak at (names,
           acronyms, numbers).
        4. Reference-list chunks are dropped; they match many
           questions by vocabulary but never answer them.
        5. The two rankings are merged with reciprocal rank fusion.

        Every result carries its cosine similarity to the question
        in `score`, however it was found.
        """

        if not query or not query.strip():

            raise ValueError(
                "Query cannot be empty"
            )

        query_embedding = (
            self.embedding_model.generate_embedding(
                query
            )
        )

        vector_hits = self.vector_store.search(
            query_embedding=query_embedding,
            top_k=self.CANDIDATES
        )

        if not vector_hits:
            return []

        if vector_hits[0]["score"] < self.MIN_RELEVANCE:

            logger.info(
                "No relevant chunk | best similarity=%s",
                vector_hits[0]["score"]
            )

            return []

        vector_hits = [
            hit
            for hit in vector_hits
            if not self._looks_like_references(hit["document"])
        ]

        keyword_hits = self._keyword_search(query)

        by_id = {hit["id"]: hit for hit in keyword_hits}

        # Vector hits carry a score, so they take precedence.
        by_id.update({hit["id"]: hit for hit in vector_hits})

        ranked_ids = reciprocal_rank_fusion([
            [hit["id"] for hit in vector_hits],
            [hit["id"] for hit in keyword_hits]
        ])[:top_k]

        results = [dict(by_id[chunk_id]) for chunk_id in ranked_ids]

        unscored = [
            result["id"]
            for result in results
            if result.get("score") is None
        ]

        if unscored:

            scores = self.vector_store.similarities(
                query_embedding,
                unscored
            )

            for result in results:

                if result.get("score") is None:

                    result["score"] = scores.get(result["id"])

        logger.info(
            "Retrieved %s chunks | top_k=%s",
            len(results),
            top_k
        )

        return results

    def _keyword_search(self, query: str) -> List[Dict]:
        """
        BM25 ranking over all chunks, without reference lists.

        The keyword index lives in memory and is rebuilt when the
        set of chunk ids changes (an upload or a delete). That is
        fine for a few thousand chunks; a larger corpus would need
        a search engine that keeps the index on disk.
        """

        ids = self.vector_store.chunk_ids()

        signature = hash(tuple(sorted(ids)))

        if signature != self._keyword_signature:

            self._keyword_chunks = [
                chunk
                for chunk in self.vector_store.all_chunks()
                if not self._looks_like_references(chunk["document"])
            ]

            self._keyword_index = BM25Index(
                [chunk["document"] for chunk in self._keyword_chunks]
            )

            self._keyword_signature = signature

        return [
            self._keyword_chunks[index]
            for index in self._keyword_index.rank(
                query,
                self.CANDIDATES
            )
        ]

    # =====================================
    # Document Overview Retrieval
    # =====================================

    # Below this similarity the question does not point at any
    # particular document ("summarise this paper"), so the most
    # recently uploaded one is used.
    MIN_TOPIC_SIMILARITY = 0.35

    def retrieve_overview(
        self,
        query: str,
        max_chunks: int = 8
    ) -> List[Dict]:
        """
        Retrieve chunks spread across one whole document.

        Used for questions about a document as a whole (summaries,
        "what is this paper about"). Similarity search is the wrong
        tool for those: no passage resembles the question, so it
        returns near-random chunks, often the reference list.

        Steps:
            1. Choose the document.
            2. Drop reference-list chunks.
            3. Take the opening chunks (title, abstract, intro),
               the closing chunk (conclusion) and evenly spaced
               chunks in between.
        """

        source = self._choose_document(query)

        if source is None:
            return []

        chunks = [
            chunk
            for chunk in self.vector_store.get_document_chunks(source)
            if not self._looks_like_references(chunk["document"])
        ]

        selected = self._sample_across(chunks, max_chunks)

        logger.info(
            "Overview retrieval | source=%s | chunks=%s of %s",
            source,
            len(selected),
            len(chunks)
        )

        return selected

    def _choose_document(self, query: str):
        """
        Pick the document a whole-document question is about.

        If the question names a topic, the document whose chunks
        match it best wins. If it only says "this paper", nothing
        matches well, and the most recently uploaded document is
        used.
        """

        sources = self.vector_store.list_sources()

        if not sources:
            return None

        if len(sources) == 1:
            return next(iter(sources))

        hits = self.retrieve(query, top_k=8)

        best_score = max(
            (hit.get("score") or 0.0 for hit in hits),
            default=0.0
        )

        if best_score >= self.MIN_TOPIC_SIMILARITY:

            totals: Dict[str, float] = {}

            for hit in hits:

                source = (
                    (hit.get("metadata") or {})
                    .get("source", "unknown")
                )

                totals[source] = (
                    totals.get(source, 0.0)
                    + (hit.get("score") or 0.0)
                )

            return max(totals, key=totals.get)

        return max(
            sources,
            key=lambda source: sources[source]["uploaded_at"]
        )

    @staticmethod
    def _looks_like_references(text: str) -> bool:
        """
        True for chunks that are mostly a bibliography: several
        numbered citations ("[12] A. Author, ...") or DOIs / URLs.
        """

        numbered = len(re.findall(r"\[\d{1,3}\]\s+[A-Z]", text))

        links = len(
            re.findall(r"doi\.org|doi:|https?://", text, flags=re.I)
        )

        return numbered >= 3 or links >= 3

    @staticmethod
    def _sample_across(
        chunks: List[Dict],
        max_chunks: int
    ) -> List[Dict]:
        """
        Opening chunks, the last chunk, and evenly spaced chunks
        in between, returned in reading order.
        """

        if len(chunks) <= max_chunks:
            return chunks

        opening = min(3, max_chunks)

        picked = set(range(opening))

        picked.add(len(chunks) - 1)

        remaining = max_chunks - len(picked)

        if remaining > 0:

            # Evenly spaced positions strictly inside the body.
            span = len(chunks) - 1 - opening

            for step in range(1, remaining + 1):

                picked.add(
                    opening
                    + round(step * span / (remaining + 1))
                )

        return [chunks[index] for index in sorted(picked)]

