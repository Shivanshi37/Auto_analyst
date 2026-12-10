"""
source_triangulator.py

Production-grade source triangulation system.

Purpose:
--------
Evaluates agreement across multiple
retrieved sources to improve trust.

Responsibilities:
-----------------
1. Detect cross-source agreement
2. Detect conflicting claims
3. Measure semantic consistency
4. Estimate trust confidence
5. Identify source diversity
6. Penalize duplicate evidence
7. Improve factual reliability

Why This Matters:
-----------------
If multiple independent sources support
the same claim:

→ confidence increases

If sources contradict each other:

→ trust decreases

This layer improves:
- factual reliability
- hallucination resistance
- evidence confidence
- multi-source validation
"""

import re
from collections import Counter
from typing import Dict, List, Any
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity

from app.layer3_rag.embeddings import get_embedding_model


class SourceTriangulator:
    """
    Performs multi-source validation
    and agreement analysis.
    """

    MIN_OVERLAP_THRESHOLD = 0.5

    HIGH_AGREEMENT_THRESHOLD = 0.8

    MEDIUM_AGREEMENT_THRESHOLD = 0.5

    MIN_CLAIM_LENGTH = 15

    # ======================================
    # Main Triangulation
    # ======================================
    @classmethod
    def triangulate(
        cls,
        retrieved_documents: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Analyze agreement between sources.

        Expected format:
        [
            {
                "text": "...",
                "source": "doc1.pdf"
            }
        ]

        Args:
            retrieved_documents:
                Retrieved source documents

        Returns:
            Triangulation analysis
        """

        # ==================================
        # Empty Input Handling
        # ==================================
        if not retrieved_documents:

            return cls._empty_result()

        # ==================================
        # Normalize Documents
        # ==================================
        # Chunks are grouped by the file they came from. Two chunks
        # of one document are one source, not two independent
        # sources that happen to agree.
        chunks_per_source: Dict[str, List[str]] = {}

        for doc in retrieved_documents:

            text = (
                doc.get("text", "")
                .lower()
                .strip()
            )

            source = doc.get("source") or "unknown"

            chunks_per_source.setdefault(
                source, []
            ).append(text)

        total_chunks = len(retrieved_documents)

        normalized_docs = [
            {
                "text": " ".join(texts),
                "source": source
            }
            for source, texts in chunks_per_source.items()
        ]

        # Agreement needs at least two different documents.
        if len(normalized_docs) < 2:

            return cls._single_source_result(
                total_chunks=total_chunks
            )

        # ==================================
        # Extract Claims
        # ==================================
        source_claims = []

        for doc in normalized_docs:

            claims = cls._extract_claims(
                doc["text"]
            )

            source_claims.append({
                "source": doc["source"],
                "claims": claims
            })

        # ==================================
        # Compare Source Agreement
        # ==================================
        agreement_pairs = 0

        conflict_pairs = 0

        duplicate_sources = 0

        pair_results = []

        total_pairs = 0

        for i in range(
            len(source_claims)
        ):

            for j in range(
                i + 1,
                len(source_claims)
            ):

                total_pairs += 1

                source_a = source_claims[i]

                source_b = source_claims[j]

                similarity = (
                    cls._calculate_similarity(
                        source_a["claims"],
                        source_b["claims"]
                    )
                )


                pair_result = {
                    "source_a": (
                        source_a["source"]
                    ),
                    "source_b": (
                        source_b["source"]
                    ),
                    "similarity": (
                        round(similarity, 2)
                    )
                }

                pair_results.append(
                    pair_result
                )

                # ==========================
                # Agreement Detection
                # ==========================
                if similarity >= 0.60:

                    agreement_pairs += 1

                # ==========================
                # Conflict Detection
                # ==========================
                elif similarity <= 0.35:

                    conflict_pairs += 1

                # ==========================
                # Duplicate Detection
                # ==========================
                if similarity >= 0.95:

                    duplicate_sources += 1

        # ==================================
        # Agreement Score
        # ==================================
        # Embedding similarity can show that two documents say
        # similar things. It cannot show that they contradict each
        # other: low similarity usually just means they are about
        # different topics. So low-similarity pairs are counted as
        # "unrelated", agreement is measured only over the pairs
        # that are related, and no conflict score is reported.
        unrelated_pairs = conflict_pairs

        related_pairs = total_pairs - unrelated_pairs

        if related_pairs == 0:

            return cls._unrelated_sources_result(
                total_chunks=total_chunks,
                unique_sources=len(normalized_docs),
                pair_results=pair_results
            )

        agreement_score = round(
            agreement_pairs / related_pairs,
            2
        )

        conflict_score = None

        unique_sources = len(normalized_docs)

        diversity_score = round(
            unique_sources
            /
            max(total_chunks, 1),
            2
        )

        # ==================================
        # Trust Score
        # ==================================
        trust_score = round(
            (
                agreement_score * 0.6
                +
                diversity_score * 0.4
            ),
            2
        )

        # ==================================
        # Final Status
        # ==================================
        if (
            agreement_score
            >= cls.HIGH_AGREEMENT_THRESHOLD
        ):

            status = "high_agreement"

        elif (
            agreement_score
            >= cls.MEDIUM_AGREEMENT_THRESHOLD
        ):

            status = "medium_agreement"

        else:

            status = "low_agreement"

        # ==================================
        # Final Result
        # ==================================
        return {
            "status": status,

            "agreement_score": (
                agreement_score
            ),

            "conflict_score": (
                conflict_score
            ),

            "trust_score": (
                trust_score
            ),

            "agreement_measurable": True,

            "total_chunks": total_chunks,

            "total_sources": unique_sources,

            "unique_sources": (
                unique_sources
            ),

            "duplicate_sources": (
                duplicate_sources
            ),

            "source_diversity_score": (
                diversity_score
            ),

            "agreement_pairs": (
                agreement_pairs
            ),

            "conflicting_pairs": 0,

            "unrelated_pairs": unrelated_pairs,

            "pairwise_analysis": (
                pair_results
            )
        }

    # ======================================
    # Claim Extraction
    # ======================================
    @classmethod
    def _extract_claims(
        cls,
        text: str
    ) -> List[str]:
        """
        Extract meaningful claims.
        """

        sentences = re.split(
            r"[.!?]",
            text
        )

        claims = []

        for sentence in sentences:

            sentence = sentence.strip()

            if (
                len(sentence)
                >= cls.MIN_CLAIM_LENGTH
            ):

                claims.append(sentence)

        return claims

    # ======================================
    # Similarity Calculation
    # ======================================
    @classmethod
    def _calculate_similarity(
        cls,
        claims_a: List[str],
        claims_b: List[str]
    ) -> float:
        """
        Calculate semantic similarity using embeddings.
        """

        if not claims_a or not claims_b:
            return 0.0

        text_a = " ".join(claims_a)
        text_b = " ".join(claims_b)


        embedding_a = (
            get_embedding_model()
            .generate_embedding_numpy(text_a)
            .reshape(1, -1)
        )

        embedding_b = (
            get_embedding_model()
            .generate_embedding_numpy(text_b)
            .reshape(1, -1)
        )

        similarity = cosine_similarity(
            embedding_a,
            embedding_b
        )[0][0]

        return round(float(similarity), 2)
    # ======================================
    # Empty Result
    # ======================================
    @staticmethod
    def _empty_result() -> Dict[str, Any]:
        """
        Standard empty-source result.
        """

        return {
            "status": "no_sources",
            "agreement_measurable": False,
            "total_chunks": 0,
            "agreement_score": 0.0,
            "conflict_score": 1.0,
            "trust_score": 0.0,
            "total_sources": 0,
            "unique_sources": 0,
            "duplicate_sources": 0,
            "source_diversity_score": 0.0,
            "agreement_pairs": 0,
            "conflicting_pairs": 0,
            "pairwise_analysis": []
        }

    @staticmethod
    def _single_source_result(
        total_chunks: int
    ) -> Dict[str, Any]:
        """
        Result when every retrieved chunk comes from one document.

        Agreement between sources cannot be measured with a single
        source, so the scores are None (not 1.0) and
        `agreement_measurable` tells the confidence calculator to
        leave these components out.
        """

        return {
            "status": "single_source",
            "agreement_measurable": False,
            "agreement_score": None,
            "conflict_score": None,
            "trust_score": None,
            "total_chunks": total_chunks,
            "total_sources": 1,
            "unique_sources": 1,
            "duplicate_sources": 0,
            "source_diversity_score": round(
                1 / max(total_chunks, 1), 2
            ),
            "agreement_pairs": 0,
            "conflicting_pairs": 0,
            "pairwise_analysis": []
        }

    @staticmethod
    def _unrelated_sources_result(
        total_chunks: int,
        unique_sources: int,
        pair_results: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Result when the retrieved documents are about different
        things. There is nothing to agree or disagree on, so
        agreement is not measurable and is left out of confidence.
        """

        return {
            "status": "unrelated_sources",
            "agreement_measurable": False,
            "agreement_score": None,
            "conflict_score": None,
            "trust_score": None,
            "total_chunks": total_chunks,
            "total_sources": unique_sources,
            "unique_sources": unique_sources,
            "duplicate_sources": 0,
            "source_diversity_score": round(
                unique_sources / max(total_chunks, 1), 2
            ),
            "agreement_pairs": 0,
            "conflicting_pairs": 0,
            "unrelated_pairs": len(pair_results),
            "pairwise_analysis": pair_results
        }

