"""
confidence_calculator.py

Production-grade confidence engine.

Purpose:
--------
Calculates final confidence score
for the entire AI pipeline.

Responsibilities:
-----------------
1. Combine multi-agent evaluation metrics
2. Apply weighted trust scoring
3. Generate interpretable confidence
4. Penalize hallucination risk
5. Support adaptive weighting
6. Detect confidence inconsistency
7. Enable enterprise trust calibration

Why This Matters:
-----------------
Confidence should NEVER rely
on a single metric.

Reliable AI confidence requires:

- quality scoring
- factual verification
- hallucination analysis
- source agreement
- retrieval quality
- strategy approval
- risk analysis

This module becomes the:
"trust calibration engine"
of the AI system.
"""

from typing import Any, Dict, Optional


class ConfidenceCalculator:
    """
    Enterprise-grade confidence engine.
    """

    # ======================================
    # Default Weights
    # ======================================
    DEFAULT_WEIGHTS = {
        "quality_score": 0.25,
        "verification_score": 0.25,
        "source_agreement": 0.15,
        "hallucination_score": 0.15,
        "retrieval_score": 0.10,
        "strategy_score": 0.10
    }

    # ======================================
    # Confidence Thresholds
    # ======================================
    HIGH_CONFIDENCE_THRESHOLD = 0.85

    MEDIUM_CONFIDENCE_THRESHOLD = 0.60

    LOW_CONFIDENCE_THRESHOLD = 0.40

    # ======================================
    # Main Confidence Calculation
    # ======================================
    @classmethod
    def calculate(
        cls,
        quality_result: Dict[str, Any],
        verification_result: Dict[str, Any],
        hallucination_result: Dict[str, Any],
        triangulation_result: Dict[str, Any],
        strategy_result: Dict[str, Any],
        custom_weights: Dict[str, float] = None,
        average_retrieval_score: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Calculate final confidence score.

        Args:
            quality_result:
                Output from QualityScorer

            verification_result:
                Output from VerificationAgent

            hallucination_result:
                Output from HallucinationDetector

            triangulation_result:
                Output from SourceTriangulator

            strategy_result:
                Output from VerificationStrategy

            custom_weights:
                Optional custom weighting

        Returns:
            Confidence analysis
        """

        # ==================================
        # Weights
        # ==================================
        weights = (
            custom_weights
            or cls.DEFAULT_WEIGHTS
        )

        # ==================================
        # Extract Metrics
        # ==================================
        quality_score = (
            quality_result.get(
                "final_quality_score",
                0.0
            )
        )

        verification_score = (
            verification_result.get(
                "verification_score",
                0.0
            )
        )

        # Source agreement only counts when at least two
        # different documents were retrieved.
        agreement_measurable = triangulation_result.get(
            "agreement_measurable",
            True
        )

        source_agreement = (
            triangulation_result.get(
                "agreement_score",
                0.0
            )
            if agreement_measurable
            else None
        )

        hallucination_ratio = (
            hallucination_result.get(
                "hallucination_ratio",
                1.0
            )
        )

        # Mean cosine similarity between the question and the
        # retrieved chunks (None when the caller did not supply it).
        retrieval_score = average_retrieval_score

        if retrieval_score is not None:
            retrieval_score = max(
                0.0,
                min(1.0, retrieval_score)
            )

        strategy_passed = (
            strategy_result.get(
                "passed",
                False
            )
        )

        strategy_score = (
            1.0
            if strategy_passed
            else 0.0
        )

        # ==================================
        # Hallucination Confidence
        # ==================================
        hallucination_score = max(
            0.0,
            1.0 - hallucination_ratio
        )

        # ==================================
        # Weighted Confidence
        # ==================================
        components = {
            "quality_score": quality_score,
            "verification_score": verification_score,
            "source_agreement": source_agreement,
            "hallucination_score": hallucination_score,
            "retrieval_score": retrieval_score,
            "strategy_score": strategy_score
        }

        # A component is None when it could not be measured (for
        # example source agreement when only one document was
        # retrieved). Those are left out and the remaining weights
        # are rescaled to sum to 1, instead of counting an
        # unmeasured value as a perfect or a zero score.
        measured = {
            name: value
            for name, value in components.items()
            if value is not None
        }

        total_weight = sum(
            weights[name] for name in measured
        )

        confidence_score = round(
            sum(
                value * weights[name]
                for name, value in measured.items()
            ) / total_weight,
            2
        ) if total_weight else 0.0

        excluded_components = [
            name
            for name, value in components.items()
            if value is None
        ]

        confidence_score = max(
            0.0,
            min(1.0, confidence_score)
        )

        # ==================================
        # Confidence Level
        # ==================================
        confidence_level = (
            cls._determine_level(
                confidence_score
            )
        )

        # ==================================
        # Reliability Grade
        # ==================================
        reliability_grade = (
            cls._calculate_grade(
                confidence_score
            )
        )

        # ==================================
        # Calibration Analysis
        # ==================================
        calibration_analysis = (
            cls._analyze_calibration(
                quality_score=(
                    quality_score
                ),
                verification_score=(
                    verification_score
                ),
                hallucination_ratio=(
                    hallucination_ratio
                )
            )
        )

        # ==================================
        # Trust Summary
        # ==================================
        trust_summary = (
            cls._generate_summary(
                confidence_score=(
                    confidence_score
                ),
                confidence_level=(
                    confidence_level
                ),
                hallucination_ratio=(
                    hallucination_ratio
                )
            )
        )

        # ==================================
        # Final Result
        # ==================================
        return {
            "confidence_score": (
                confidence_score
            ),

            "confidence_level": (
                confidence_level
            ),

            "reliability_grade": (
                reliability_grade
            ),

            "trust_summary": (
                trust_summary
            ),

            "calibration_analysis": (
                calibration_analysis
            ),

            "score_breakdown": {
                "quality_score":
                    quality_score,

                "verification_score":
                    verification_score,

                "source_agreement":
                    source_agreement,

                "hallucination_score":
                    hallucination_score,

                "retrieval_score":
                    retrieval_score,

                "strategy_score":
                    strategy_score
            },

            "excluded_components": excluded_components,

            "weights_used": weights
        }

    # ======================================
    # Confidence Level
    # ======================================
    @classmethod
    def _determine_level(
        cls,
        confidence_score: float
    ) -> str:
        """
        Determine confidence label.
        """

        if (
            confidence_score
            >= cls.HIGH_CONFIDENCE_THRESHOLD
        ):

            return "high"

        elif (
            confidence_score
            >= cls.MEDIUM_CONFIDENCE_THRESHOLD
        ):

            return "medium"

        elif (
            confidence_score
            >= cls.LOW_CONFIDENCE_THRESHOLD
        ):

            return "low"

        return "very_low"

    # ======================================
    # Reliability Grade
    # ======================================
    @staticmethod
    def _calculate_grade(
        confidence_score: float
    ) -> str:
        """
        Convert score to enterprise grade.
        """

        if confidence_score >= 0.9:

            return "A"

        elif confidence_score >= 0.8:

            return "B"

        elif confidence_score >= 0.7:

            return "C"

        elif confidence_score >= 0.6:

            return "D"

        return "F"

    # ======================================
    # Calibration Analysis
    # ======================================
    @staticmethod
    def _analyze_calibration(
        quality_score: float,
        verification_score: float,
        hallucination_ratio: float
    ) -> Dict[str, Any]:
        """
        Detect confidence inconsistencies.
        """

        warnings = []

        # High quality but low verification
        if (
            quality_score > 0.8
            and verification_score < 0.5
        ):

            warnings.append(
                "High fluency but weak "
                "factual grounding."
            )

        # High hallucination
        if hallucination_ratio > 0.5:

            warnings.append(
                "Elevated hallucination risk."
            )

        return {
            "well_calibrated":
                len(warnings) == 0,

            "warnings":
                warnings
        }

    # ======================================
    # Trust Summary
    # ======================================
    @staticmethod
    def _generate_summary(
        confidence_score: float,
        confidence_level: str,
        hallucination_ratio: float
    ) -> str:
        """
        Human-readable trust summary.
        """

        if (
            confidence_level == "high"
            and hallucination_ratio < 0.2
        ):

            return (
                "Response is highly "
                "trustworthy."
            )

        if confidence_level == "medium":

            return (
                "Response appears reasonably "
                "reliable but should be "
                "reviewed for critical use."
            )

        if confidence_level == "low":

            return (
                "Response has limited "
                "verification confidence."
            )

        return (
            "Response is not sufficiently "
            "trustworthy."
        )