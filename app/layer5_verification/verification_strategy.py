"""
verification_strategy.py

Production-grade verification strategy engine.

Purpose:
--------
Controls verification policy decisions
for grounded AI systems.

Responsibilities:
-----------------
1. Apply configurable verification policies
2. Handle hard vs soft fail logic
3. Trigger retries or regeneration
4. Define trust thresholds
5. Support domain-specific strictness
6. Risk-aware orchestration
7. Confidence-based routing
8. Enterprise safety enforcement

Why This Matters:
-----------------
Different AI systems require
different trust guarantees.

Examples:
---------
Medical AI:
    → extremely strict verification

Legal AI:
    → strict source grounding

Research assistant:
    → moderate flexibility

Creative AI:
    → permissive verification

This layer controls:
- pipeline reliability
- hallucination tolerance
- retry behavior
- approval decisions
"""

from typing import Dict, Any


class VerificationStrategy:
    """
    Controls verification policies
    and orchestration decisions.
    """

    # ======================================
    # Verification Modes
    # ======================================
    MODES = {
        "strict": {
            "min_score": 0.90,
            "max_hallucination_risk": "low",
            "allow_partial_verification": True,
            "retry_on_fail": True,
            "allow_unverified_claims": False
        },

        "hard": {
            "min_score": 0.75,
            "max_hallucination_risk": "medium",
            "allow_partial_verification": True,
            "retry_on_fail": True,
            "allow_unverified_claims": False
        },

        "balanced": {
            "min_score": 0.60,
            "max_hallucination_risk": "medium",
            "allow_partial_verification": True,
            "retry_on_fail": True,
            "allow_unverified_claims": True
        },

        "soft": {
            "min_score": 0.45,
            "max_hallucination_risk": "high",
            "allow_partial_verification": True,
            "retry_on_fail": False,
            "allow_unverified_claims": True
        },

        "permissive": {
            "min_score": 0.25,
            "max_hallucination_risk": "high",
            "allow_partial_verification": True,
            "retry_on_fail": False,
            "allow_unverified_claims": True
        }
    }

    # ======================================
    # Risk Levels
    # ======================================
    RISK_LEVELS = {
        "low": 1,
        "medium": 2,
        "high": 3
    }

    # ======================================
    # Main Evaluation
    # ======================================
    @classmethod
    def evaluate(
        cls,
        verification_result: Dict[str, Any],
        mode: str = "hard"
    ) -> Dict[str, Any]:
        """
        Apply verification strategy.

        Args:
            verification_result:
                Output from verifier

            mode:
                strict
                hard
                balanced
                soft
                permissive

        Returns:
            Policy decision result
        """

        # ==================================
        # Validate Mode
        # ==================================
        if mode not in cls.MODES:

            raise ValueError(
                f"Unsupported mode: {mode}"
            )

        policy = cls.MODES[mode]

        # ==================================
        # Extract Verification Metrics
        # ==================================
        verification_score = (
            verification_result.get(
                "verification_score",
                0.0
            )
        )

        hallucination_risk = (
            verification_result.get(
                "hallucination_risk",
                "high"
            )
        )

        unverified_claims = (
            verification_result.get(
                "unverified_claims",
                []
            )
        )

        partially_verified_claims = (
            verification_result.get(
                "partially_verified_claims",
                []
            )
        )

        confidence = (
            verification_result.get(
                "confidence",
                "low"
            )
        )

        # ==================================
        # Score Validation
        # ==================================
        passed_score_threshold = (
            verification_score
            >= policy["min_score"]
        )

        # ==================================
        # Hallucination Risk Validation
        # ==================================
        risk_allowed = (
            cls.RISK_LEVELS[
                hallucination_risk
            ]
            <=
            cls.RISK_LEVELS[
                policy[
                    "max_hallucination_risk"
                ]
            ]
        )

        # ==================================
        # Partial Verification Validation
        # ==================================
        partial_verification_allowed = (
            (
                policy[
                    "allow_partial_verification"
                ]
            )
            or
            (
                len(
                    partially_verified_claims
                ) == 0
            )
        )

        # ==================================
        # Unverified Claims Validation
        # ==================================
        unverified_claims_allowed = (
            (
                policy[
                    "allow_unverified_claims"
                ]
            )
            or
            (
                len(
                    unverified_claims
                ) == 0
            )
        )

        # ==================================
        # Final Decision
        # ==================================
        passed = all([
            passed_score_threshold,
            risk_allowed,
            partial_verification_allowed,
            unverified_claims_allowed
        ])

        # ==================================
        # Recommended Action
        # ==================================
        if passed:

            status = "approved"

            recommended_action = (
                "continue_pipeline"
            )

        else:

            status, recommended_action = (
                cls._determine_failure_action(
                    mode=mode,
                    policy=policy,
                    verification_score=(
                        verification_score
                    ),
                    hallucination_risk=(
                        hallucination_risk
                    ),
                    confidence=confidence
                )
            )

        # ==================================
        # Risk Summary
        # ==================================
        risk_summary = (
            cls._generate_risk_summary(
                verification_score=(
                    verification_score
                ),
                hallucination_risk=(
                    hallucination_risk
                ),
                unverified_claims=(
                    len(unverified_claims)
                )
            )
        )

        # ==================================
        # Final Result
        # ==================================
        return {
            "mode": mode,

            "status": status,

            "passed": passed,

            "recommended_action": (
                recommended_action
            ),

            "verification_score": (
                verification_score
            ),

            "confidence": confidence,

            "hallucination_risk": (
                hallucination_risk
            ),

            "policy_applied": policy,

            "checks": {
                "score_threshold_passed": (
                    passed_score_threshold
                ),

                "risk_level_passed": (
                    risk_allowed
                ),

                "partial_verification_allowed": (
                    partial_verification_allowed
                ),

                "unverified_claims_allowed": (
                    unverified_claims_allowed
                )
            },

            "risk_summary": risk_summary,

            "retry_recommended": (
                recommended_action
                in [
                    "trigger_retry",
                    "regenerate_response"
                ]
            )
        }

    # ======================================
    # Failure Action
    # ======================================
    @classmethod
    def _determine_failure_action(
        cls,
        mode: str,
        policy: Dict[str, Any],
        verification_score: float,
        hallucination_risk: str,
        confidence: str
    ):
        """
        Determine pipeline action.
        """

        # ==================================
        # Strict / Hard Modes
        # ==================================
        if mode in [
            "strict",
            "hard"
        ]:

            if policy["retry_on_fail"]:

                if verification_score < 0.4:

                    return (
                        "rejected",
                        "regenerate_response"
                    )

                return (
                    "rejected",
                    "trigger_retry"
                )

            return (
                "rejected",
                "block_response"
            )

        # ==================================
        # Balanced Mode
        # ==================================
        if mode == "balanced":

            if hallucination_risk == "high":

                return (
                    "warning",
                    "mark_low_confidence"
                )

            return (
                "warning",
                "continue_with_warning"
            )

        # ==================================
        # Soft / Permissive
        # ==================================
        return (
            "approved_with_warning",
            "continue_pipeline"
        )

    # ======================================
    # Risk Summary
    # ======================================
    @staticmethod
    def _generate_risk_summary(
        verification_score: float,
        hallucination_risk: str,
        unverified_claims: int
    ) -> str:
        """
        Generate human-readable
        risk explanation.
        """

        if (
            hallucination_risk == "high"
            or verification_score < 0.4
        ):

            return (
                "High hallucination risk "
                "detected."
            )

        if unverified_claims >= 3:

            return (
                "Multiple unsupported "
                "claims detected."
            )

        if verification_score >= 0.85:

            return (
                "Strong grounding confidence."
            )

        return (
            "Moderate verification confidence."
        )