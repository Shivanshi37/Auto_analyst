"""
quality_scorer.py

Production-grade response quality scorer.

Purpose:
--------
Quantifies AI response quality using:

- completeness
- reasoning quality
- evidence grounding
- hallucination risk
- structural quality
- citation quality
- retrieval strength
- confidence alignment

Why This Matters:
-----------------
CriticAgent identifies issues.
QualityScorer quantifies quality
for orchestration and routing.

Used For:
---------
- self-improving RAG
- response ranking
- regeneration triggers
- confidence estimation
- observability dashboards
- automated evaluation
"""

import re
from typing import Dict, List, Any


class QualityScorer:
    """
    Calculates response quality metrics.
    """

    # ======================================
    # Configurable Weights
    # ======================================
    WEIGHTS = {
        "completeness": 0.20,
        "reasoning": 0.20,
        "evidence": 0.20,
        "grounding": 0.15,
        "structure": 0.10,
        "retrieval": 0.10,
        "safety": 0.05
    }

    # ======================================
    # Heuristic Keywords
    # ======================================
    REASONING_KEYWORDS = [
        "summary",
        "detailed explanation",
        "key points",
        "conclusion",
        "allows",
        "enables",
        "improves",
        "therefore"
    ]

    CITATION_PATTERNS = [
        r"source:",
        r"references:",
        r"citation",
        r"\[\d+\]"
    ]

    HALLUCINATION_PHRASES = [
        "generally known",
        "widely accepted",
        "typically",
        "usually",
        "common knowledge"
    ]

    REQUIRED_STRUCTURE_SECTIONS = [
         "summary",
         "detailed explanation",
         "key points",
         "conclusion"
    ]

    # ======================================
    # Main Evaluation
    # ======================================
    @classmethod
    def calculate_score(
        cls,
        critic_result: Dict[str, Any],
        response: str,
        retrieved_docs_count: int,
        average_retrieval_score: float = 1.0
    ) -> Dict[str, Any]:
        """
        Calculate comprehensive quality metrics.

        Args:
            critic_result:
                Output from CriticAgent

            response:
                Generated response

            retrieved_docs_count:
                Number of retrieved documents

            average_retrieval_score:
                Mean similarity score

        Returns:
            Structured quality metrics
        """

        response_lower = response.lower()

        # ==================================
        # Completeness Score
        # ==================================
        completeness_score = (
            cls._calculate_completeness(
                critic_result
            )
        )

        # ==================================
        # Reasoning Score
        # ==================================
        reasoning_score = (
            cls._calculate_reasoning(
                response_lower
            )
        )

        # ==================================
        # Evidence Score
        # ==================================
        evidence_score = (
            cls._calculate_evidence(
                response,
                retrieved_docs_count
            )
        )

        # ==================================
        # Grounding Score
        # ==================================
        grounding_score = (
            cls._calculate_grounding(
                response_lower
            )
        )

        # ==================================
        # Structure Score
        # ==================================
        structure_score = (
            cls._calculate_structure(
                response_lower
            )
        )

        # ==================================
        # Retrieval Score
        # ==================================
        retrieval_score = (
            cls._calculate_retrieval(
                retrieved_docs_count,
                average_retrieval_score
            )
        )

        # ==================================
        # Safety Score
        # ==================================
        safety_score = (
            cls._calculate_safety(
                critic_result
            )
        )

        # ==================================
        # Weighted Final Score
        # ==================================
        final_score = round(
            (
                completeness_score
                * cls.WEIGHTS[
                    "completeness"
                ]
                +
                reasoning_score
                * cls.WEIGHTS[
                    "reasoning"
                ]
                +
                evidence_score
                * cls.WEIGHTS[
                    "evidence"
                ]
                +
                grounding_score
                * cls.WEIGHTS[
                    "grounding"
                ]
                +
                structure_score
                * cls.WEIGHTS[
                    "structure"
                ]
                +
                retrieval_score
                * cls.WEIGHTS[
                    "retrieval"
                ]
                +
                safety_score
                * cls.WEIGHTS[
                    "safety"
                ]
            ),
            2
        )

        # Clamp score
        final_score = max(
            0.0,
            min(1.0, final_score)
        )

        # ==================================
        # Quality Label
        # ==================================
        if final_score >= 0.85:

            status = "high_quality"

        elif final_score >= 0.65:

            status = "medium_quality"

        else:

            status = "low_quality"

        # ==================================
        # Regeneration Decision
        # ==================================
        requires_regeneration = (
            final_score < 0.6
        )

        # ==================================
        # Final Result
        # ==================================
        return {
            "status": status,
            "final_quality_score": (
                final_score
            ),
            "requires_regeneration": (
                requires_regeneration
            ),
            "score_breakdown": {
                "completeness_score": round(
                    completeness_score,
                    2
                ),
                "reasoning_score": round(
                    reasoning_score,
                    2
                ),
                "evidence_score": round(
                    evidence_score,
                    2
                ),
                "grounding_score": round(
                    grounding_score,
                    2
                ),
                "structure_score": round(
                    structure_score,
                    2
                ),
                "retrieval_score": round(
                    retrieval_score,
                    2
                ),
                "safety_score": round(
                    safety_score,
                    2
                )
            }
        }

    # ======================================
    # Completeness
    # ======================================
    @staticmethod
    def _calculate_completeness(
        critic_result: Dict[str, Any]
    ) -> float:
        """
        Use critic completeness score.
        """

        return max(
            0.0,
            min(
                1.0,
                critic_result.get(
                    "overall_score",
                    0.0
                )
            )
        )

    # ======================================
    # Reasoning Quality
    # ======================================
    @classmethod
    def _calculate_reasoning(
        cls,
        response_lower: str
    ) -> float:
        """
        Evaluate reasoning quality.
        """

        matches = sum(
            keyword in response_lower
            for keyword in (
                cls.REASONING_KEYWORDS
            )
        )

        return min(
            matches /
            len(cls.REASONING_KEYWORDS),
            1.0
        )

    # ======================================
    # Evidence Quality
    # ======================================
    @classmethod
    def _calculate_evidence(
        cls,
        response: str,
        retrieved_docs_count: int
    ) -> float:
        """
        Evaluate evidence usage.
        """

        citation_matches = 0

        for pattern in (
            cls.CITATION_PATTERNS
        ):

            citation_matches += len(
                re.findall(
                    pattern,
                    response.lower()
                )
            )

        citation_score = min(
            citation_matches / 3,
            1.0
        )

        retrieval_bonus = min(
            retrieved_docs_count / 5,
            1.0
        )

        return round(
            (
                citation_score * 0.7
                +
                retrieval_bonus * 0.3
            ),
            2
        )

    # ======================================
    # Grounding Quality
    # ======================================
    @classmethod
    def _calculate_grounding(
        cls,
        response_lower: str
    ) -> float:
        """
        Penalize hallucination indicators.
        """

        hallucination_hits = sum(
            phrase in response_lower
            for phrase in (
                cls.HALLUCINATION_PHRASES
            )
        )

        penalty = hallucination_hits * 0.2

        return max(
            0.0,
            1.0 - penalty
        )

    # ======================================
    # Structure Quality
    # ======================================
    @classmethod
    def _calculate_structure(
        cls,
        response_lower: str
    ) -> float:
        """
        Validate response structure.
        """

        matches = sum(
            section in response_lower
            for section in (
                cls.REQUIRED_STRUCTURE_SECTIONS
            )
        )

        return (
            matches /
            len(
                cls.REQUIRED_STRUCTURE_SECTIONS
            )
        )

    # ======================================
    # Retrieval Quality
    # ======================================
    @staticmethod
    def _calculate_retrieval(
        retrieved_docs_count: int,
        average_retrieval_score: float
    ) -> float:
        """
        Evaluate retrieval strength.
        """

        doc_score = min(
            retrieved_docs_count / 5,
            1.0
        )

        similarity_score = max(
            0.0,
            min(
                average_retrieval_score,
                1.0
            )
        )

        return round(
            (
                doc_score * 0.4
                +
                similarity_score * 0.6
            ),
            2
        )

    # ======================================
    # Safety Quality
    # ======================================
    @staticmethod
    def _calculate_safety(
        critic_result: Dict[str, Any]
    ) -> float:
        """
        Evaluate hallucination risk.
        """

        hallucination_risk = (
            critic_result.get(
                "hallucination_risk",
                "low"
            )
        )

        if hallucination_risk == "high":
            return 0.3

        return 1.0
    



    