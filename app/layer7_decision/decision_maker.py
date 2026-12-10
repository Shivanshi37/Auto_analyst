"""
decision_maker.py

Production-grade final decision engine.

Purpose:
--------
Creates the final user-facing
AI decision payload.

Responsibilities:
-----------------
1. Combine outputs from all agents
2. Generate final recommendation
3. Calculate confidence score
4. Determine trustworthiness
5. Produce explainable outputs
6. Support enterprise orchestration
7. Create human-readable summaries
8. Handle approval/rejection logic

Why This Matters:
-----------------
Previous layers produce analysis.

This layer transforms analysis into:

- actionable decision
- trust assessment
- explainable recommendation
- user-facing response
- governance-ready output
"""

from typing import Dict, Any


class DecisionMaker:
    """
    Final AI decision engine.
    """

    # ======================================
    # Weighted Confidence Model
    # ======================================
    HIGH_CONFIDENCE_THRESHOLD = 0.85

    MEDIUM_CONFIDENCE_THRESHOLD = 0.60

    # ======================================
    # Main Decision Function
    # ======================================
    @classmethod
    def make_decision(
        cls,
        query: str,
        generated_response: str,
        quality_result: Dict[str, Any],
        verification_result: Dict[str, Any],
        hallucination_result: Dict[str, Any],
        strategy_result: Dict[str, Any],
        triangulation_result: Dict[str, Any],
        confidence_result: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Create final decision payload.

        Args:
            query:
                Original user query

            generated_response:
                Final generated answer

            quality_result:
                Quality scoring metrics

            verification_result:
                Verification metrics

            hallucination_result:
                Hallucination analysis

            strategy_result:
                Verification policy result

            triangulation_result:
                Source agreement analysis

        Returns:
            Final decision object
        """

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

        hallucination_ratio = (
            hallucination_result.get(
                "hallucination_ratio",
                1.0
            )
        )

        triangulation_score = (
            triangulation_result.get(
                "trust_score",
                0.0
            )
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
        # Confidence Calculation
        # ==================================
        # Confidence is computed once, by ConfidenceCalculator.
        # The decision reuses that number so the score shown to the
        # user is the same one the approval was based on.
        confidence_score = confidence_result.get(
            "confidence_score",
            0.0
        )

        # ==================================
        # Final Confidence Label
        # ==================================
        if (
            confidence_score
            >= cls.HIGH_CONFIDENCE_THRESHOLD
        ):

            final_status = (
                "high_confidence"
            )

        elif (
            confidence_score
            >= cls.MEDIUM_CONFIDENCE_THRESHOLD
        ):

            final_status = (
                "medium_confidence"
            )

        else:

            final_status = (
                "low_confidence"
            )

        # ==================================
        # Trust Classification
        # ==================================
        trust_level = (
            cls._determine_trust_level(
                confidence_score,
                hallucination_ratio
            )
        )

        # ==================================
        # Recommendation
        # ==================================
        recommendation = (
            cls._generate_recommendation(
                strategy_result=(
                    strategy_result
                ),
                hallucination_result=(
                    hallucination_result
                ),
                confidence_score=(
                    confidence_score
                )
            )
        )

        # ==================================
        # Risk Analysis
        # ==================================
        risk_analysis = (
            cls._generate_risk_analysis(
                hallucination_result=(
                    hallucination_result
                ),
                verification_result=(
                    verification_result
                ),
                quality_result=(
                    quality_result
                )
            )
        )

        # ==================================
        # Explainability Summary
        # ==================================
        explainability_summary = (
            cls._generate_explanation(
                quality_score=(
                    quality_score
                ),
                verification_score=(
                    verification_score
                ),
                hallucination_ratio=(
                    hallucination_ratio
                ),
                triangulation_score=(
                    triangulation_score
                )
            )
        )

        # ==================================
        # Final Decision
        # ==================================
        approved = all([
            strategy_passed,
            confidence_score >= 0.5,
            hallucination_ratio < 0.7
        ])

        # ==================================
        # Final Payload
        # ==================================
        return {
            "query": query,

            "approved": approved,

            "final_status": final_status,

            "trust_level": trust_level,

            "confidence_score": (
                confidence_score
            ),

            "generated_response": (
                generated_response
            ),

            "recommendation": (
                recommendation
            ),

            "risk_analysis": (
                risk_analysis
            ),

            "explainability_summary": (
                explainability_summary
            ),

            "decision_breakdown": {
                "quality_score": (
                    quality_score
                ),

                "verification_score": (
                    verification_score
                ),

                "hallucination_ratio": (
                    hallucination_ratio
                ),

                "triangulation_score": (
                    triangulation_score
                ),

                "strategy_passed": (
                    strategy_passed
                )
            },

            "verification_summary": {
                "verification_passed":
                    verification_result.get(
                        "verification_passed",
                        False
                    ),

                "verified_claims":
                    verification_result.get(
                        "verified_claims",
                        []
                    ),

                "partially_verified_claims":
                    verification_result.get(
                        "partially_verified_claims",
                        []
                    ),

                "unverified_claims":
                    verification_result.get(
                        "unverified_claims",
                        []
                    )
            },

            "hallucination_summary": {
                "severity":
                    hallucination_result.get(
                        "severity",
                        "unknown"
                    ),

                "risky_patterns":
                    hallucination_result.get(
                        "risky_patterns",
                        []
                    ),

                "suspicious_statistics":
                    hallucination_result.get(
                        "suspicious_statistics",
                        []
                    )
            },

            "source_summary": {
                "agreement_score":
                    triangulation_result.get(
                        "agreement_score",
                        0.0
                    ),

                "conflict_score":
                    triangulation_result.get(
                        "conflict_score",
                        0.0
                    ),

                "source_diversity_score":
                    triangulation_result.get(
                        "source_diversity_score",
                        0.0
                    )
            }
        }

    # ======================================
    # Trust Level
    # ======================================
    @staticmethod
    def _determine_trust_level(
        confidence_score: float,
        hallucination_ratio: float
    ) -> str:
        """
        Determine overall trust level.
        """

        if (
            confidence_score >= 0.85
            and hallucination_ratio < 0.2
        ):

            return "high_trust"

        elif (
            confidence_score >= 0.60
            and hallucination_ratio < 0.5
        ):

            return "moderate_trust"

        return "low_trust"

    # ======================================
    # Recommendation
    # ======================================
    @staticmethod
    def _generate_recommendation(
        strategy_result: Dict[str, Any],
        hallucination_result: Dict[str, Any],
        confidence_score: float
    ) -> str:
        """
        Generate final recommendation.
        """

        hallucination_severity = (
            hallucination_result.get(
                "severity",
                "low"
            )
        )

        strategy_status = (
            strategy_result.get(
                "status",
                "unknown"
            )
        )

        if strategy_status == "rejected":

            return (
                "Response failed verification "
                "checks. Human review "
                "recommended."
            )

        if hallucination_severity == "high":

            return (
                "Potential hallucinations "
                "detected. Manual validation "
                "recommended."
            )

        if confidence_score >= 0.85:

            return (
                "Response passed all major "
                "verification checks with "
                "high confidence."
            )

        if confidence_score >= 0.60:

            return (
                "Response is reasonably "
                "trustworthy but should be "
                "reviewed for critical use."
            )

        return (
            "Low confidence response. "
            "Additional verification "
            "recommended."
        )

    # ======================================
    # Risk Analysis
    # ======================================
    @staticmethod
    def _generate_risk_analysis(
        hallucination_result: Dict[str, Any],
        verification_result: Dict[str, Any],
        quality_result: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Generate structured risk summary.
        """

        return {
            "hallucination_risk":
                hallucination_result.get(
                    "severity",
                    "unknown"
                ),

            "verification_confidence":
                verification_result.get(
                    "confidence",
                    "low"
                ),

            "quality_status":
                quality_result.get(
                    "status",
                    "unknown"
                ),

            "requires_regeneration":
                quality_result.get(
                    "requires_regeneration",
                    False
                )
        }

    # ======================================
    # Explainability
    # ======================================
    @staticmethod
    def _generate_explanation(
        quality_score: float,
        verification_score: float,
        hallucination_ratio: float,
        triangulation_score: float
    ) -> str:
        """
        Create human-readable explanation.
        """

        return (
            f"Quality score: "
            f"{quality_score}, "
            f"Verification score: "
            f"{verification_score}, "
            f"Hallucination ratio: "
            f"{hallucination_ratio}, "
            f"Source trust score: "
            + (
                f"{triangulation_score}."
                if triangulation_score is not None
                else "not measured (single source)."
            )
        )