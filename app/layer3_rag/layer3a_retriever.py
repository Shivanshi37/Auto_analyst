"""
layer3a_retriever.py

Purpose:
--------
Retrieves semantically relevant documents
from the vector database.

Why Retrieval Matters:
----------------------
LLMs cannot remember large knowledge bases.

Retrieval-Augmented Generation (RAG)
solves this by:
1. retrieving relevant information
2. injecting context into LLM prompts

This improves:
- factual accuracy
- long-term memory
- domain knowledge
- document grounding

Architecture Flow:
------------------
User Query
    ↓
Generate Query Embedding
    ↓
Vector Similarity Search
    ↓
Retrieve Relevant Documents
    ↓
Context Builder
    ↓
LLM

Current Retrieval Strategy:
---------------------------
- Dense vector retrieval
- Semantic similarity search
- ChromaDB backend

Future Upgrade Options:
-----------------------
Later may support:
- hybrid retrieval
- BM25 search
- reranking
- metadata filtering
- multi-vector retrieval
- contextual compression
"""

import logging
import re

from typing import List, Dict

from app.layer3_rag.embeddings import (
    get_embedding_model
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

    def retrieve(
        self,
        query: str,
        top_k: int = 3
    ) -> List[Dict]:
        """
        Retrieve semantically relevant documents.

        Flow:
        -----
        1. Validate query
        2. Generate query embedding
        3. Search vector DB
        4. Return relevant results

        Args:
            query:
                User search query

            top_k:
                Number of results to retrieve

        Returns:
            List of retrieved documents
        """

        # =====================================
        # Validate Query
        # =====================================
        if not query or not query.strip():

            raise ValueError(
                "Query cannot be empty"
            )

        logger.info(
            f"Retrieving documents | "
            f"top_k={top_k}"
        )

        # =====================================
        # Generate Query Embedding
        # =====================================
        #
        # Convert text → semantic vector.
        #
        query_embedding = (
            self.embedding_model.generate_embedding(
                query
            )
        )

        # =====================================
        # Perform Vector Search
        # =====================================
        #
        # Search semantically similar
        # document embeddings.
        #
        results = self.vector_store.search(

            query_embedding=query_embedding,

            top_k=top_k
        )

        logger.info(
            f"Retrieved {len(results)} "
            f"documents"
        )

        # =====================================
        # Return Results
        # =====================================
        return results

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

