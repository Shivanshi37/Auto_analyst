"""
hallucination_detector.py

Production-grade hallucination detector.

Purpose:
--------
Detect potentially hallucinated,
fabricated, or weakly grounded claims.

Responsibilities:
-----------------
1. Detect unsupported claims
2. Estimate hallucination severity
3. Identify risky language
4. Detect fabricated certainty
5. Analyze speculative wording
6. Evaluate grounding confidence
7. Flag suspicious statistics
8. Detect source inconsistency

Why This Matters:
-----------------
LLMs can generate:
- fabricated facts
- fake statistics
- invented citations
- unsupported certainty
- misleading recommendations

This layer improves:
- factual trustworthiness
- grounded generation
- AI safety
- response reliability
"""

import re
from typing import Dict, List, Any


class HallucinationDetector:
    """
    Detect hallucination patterns
    in generated responses.
    """

    # ======================================
    # High-Risk Certainty Language
    # ======================================
    HIGH_RISK_KEYWORDS = [
        "always",
        "never",
        "guaranteed",
        "100%",
        "proven",
        "certainly",
        "undeniably",
        "everyone knows",
        "without exception",
        "completely safe",
        "fully accurate"
    ]

    # ======================================
    # Speculative Language
    # ======================================
    SPECULATIVE_KEYWORDS = [
        "might",
        "may",
        "possibly",
        "probably",
        "perhaps",
        "could",
        "appears to",
        "seems to"
    ]

    # ======================================
    # Hallucination Indicators
    # ======================================
    HALLUCINATION_PATTERNS = [
        "according to experts",
        "research proves",
        "studies show",
        "widely accepted",
        "commonly known",
        "it is believed",
        "most researchers agree"
    ]

    # ======================================
    # Fake Citation Patterns
    # ======================================
    FAKE_CITATION_PATTERNS = [
        r"\[\d+\]",
        r"\(source.*?\)",
        r"according to .* study",
        r"published research"
    ]

    HIGH_RISK_THRESHOLD = 0.7

    MEDIUM_RISK_THRESHOLD = 0.4

    # ======================================
    # Main Detection
    # ======================================
    @classmethod
    def detect(
        cls,
        response: str,
        verified_claims: List[str],
        unverified_claims: List[str],
        partially_verified_claims: List[str] = None
    ) -> Dict[str, Any]:
        """
        Detect hallucination severity.

        Args:
            response:
                Full generated response

            verified_claims:
                Context-supported claims

            unverified_claims:
                Unsupported claims

        Returns:
            Hallucination analysis
        """

        # ==================================
        # Input Validation
        # ==================================
        if not response.strip():

            return cls._empty_result()

        response_lower = response.lower()

        risky_patterns = []

        # ==================================
        # Detect High-Risk Certainty
        # ==================================
        certainty_hits = []

        for keyword in (
            cls.HIGH_RISK_KEYWORDS
        ):

            if keyword in response_lower:

                certainty_hits.append(
                    keyword
                )

                risky_patterns.append(
                    (
                        "High-certainty "
                        f"language detected: "
                        f"'{keyword}'"
                    )
                )

        # ==================================
        # Detect Speculative Language
        # ==================================
        speculative_hits = []

        for keyword in (
            cls.SPECULATIVE_KEYWORDS
        ):

            if keyword in response_lower:

                speculative_hits.append(
                    keyword
                )

        # ==================================
        # Detect Hallucination Patterns
        # ==================================
        hallucination_hits = []

        for pattern in (
            cls.HALLUCINATION_PATTERNS
        ):

            if pattern in response_lower:

                hallucination_hits.append(
                    pattern
                )

                risky_patterns.append(
                    (
                        "Potential unsupported "
                        f"authority claim: "
                        f"'{pattern}'"
                    )
                )

        # ==================================
        # Detect Suspicious Statistics
        # ==================================
        suspicious_numbers = (
            cls._detect_suspicious_statistics(
                response
            )
        )

        if suspicious_numbers:

            risky_patterns.append(
                (
                    "Potentially fabricated "
                    "statistics detected."
                )
            )

        # ==================================
        # Detect Citation Issues
        # ==================================
        fake_citation_hits = (
            cls._detect_fake_citations(
                response_lower
            )
        )

        if fake_citation_hits:

            risky_patterns.append(
                (
                    "Suspicious citation "
                    "patterns detected."
                )
            )

        # ==================================
        # Hallucination Ratio
        # ==================================
        # Partially verified claims count towards the total. Leaving
        # them out made the ratio 1.0 whenever no sentence was fully
        # verified, even if most were partially supported.
        total_claims = (
            len(verified_claims)
            +
            len(partially_verified_claims or [])
            +
            len(unverified_claims)
        )

        if total_claims == 0:

            hallucination_ratio = 1.0

        else:

            hallucination_ratio = (
                len(unverified_claims)
                /
                total_claims
            )

        hallucination_ratio = round(
            hallucination_ratio,
            2
        )

        # ==================================
        # Severity Classification
        # ==================================
        severity = (
            cls._classify_severity(
                hallucination_ratio,
                hallucination_hits,
                certainty_hits,
                fake_citation_hits
            )
        )

        # ==================================
        # Confidence Penalty
        # ==================================
        confidence_penalty = round(
            min(
                (
                    len(certainty_hits)
                    * 0.1
                    +
                    len(hallucination_hits)
                    * 0.15
                    +
                    len(fake_citation_hits)
                    * 0.2
                ),
                1.0
            ),
            2
        )

        # ==================================
        # Final Result
        # ==================================
        return {
            "hallucination_detected": (
                hallucination_ratio > 0
            ),

            "hallucination_ratio": (
                hallucination_ratio
            ),

            "severity": severity,

            "confidence_penalty": (
                confidence_penalty
            ),

            "verified_claims_count": (
                len(verified_claims)
            ),

            "unverified_claims_count": (
                len(unverified_claims)
            ),

            "speculative_language_detected": (
                speculative_hits
            ),

            "certainty_language_detected": (
                certainty_hits
            ),

            "hallucination_indicators": (
                hallucination_hits
            ),

            "suspicious_statistics": (
                suspicious_numbers
            ),

            "fake_citation_patterns": (
                fake_citation_hits
            ),

            "risky_patterns": (
                risky_patterns
            )
        }

    # ======================================
    # Severity Classification
    # ======================================
    @classmethod
    def _classify_severity(
        cls,
        hallucination_ratio: float,
        hallucination_hits: List[str],
        certainty_hits: List[str],
        fake_citation_hits: List[str]
    ) -> str:
        """
        Determine hallucination severity.
        """

        risk_score = (
            hallucination_ratio
            +
            (
                len(hallucination_hits)
                * 0.1
            )
            +
            (
                len(certainty_hits)
                * 0.05
            )
            +
            (
                len(fake_citation_hits)
                * 0.15
            )
        )

        if (
            risk_score
            >= cls.HIGH_RISK_THRESHOLD
        ):

            return "high"

        elif (
            risk_score
            >= cls.MEDIUM_RISK_THRESHOLD
        ):

            return "medium"

        return "low"

    # ======================================
    # Suspicious Statistics
    # ======================================
    @staticmethod
    def _detect_suspicious_statistics(
        response: str
    ) -> List[str]:
        """
        Detect potentially fabricated
        numeric claims.
        """

        suspicious_numbers = []

        numbers = re.findall(
            r"\d+(?:\.\d+)?%",
            response
        )

        for number in numbers:

            suspicious_numbers.append(
                number
            )

        return suspicious_numbers

    # ======================================
    # Citation Detection
    # ======================================
    @classmethod
    def _detect_fake_citations(
        cls,
        response_lower: str
    ) -> List[str]:
        """
        Detect suspicious citation patterns.
        """

        matches = []

        for pattern in (
            cls.FAKE_CITATION_PATTERNS
        ):

            findings = re.findall(
                pattern,
                response_lower
            )

            matches.extend(findings)

        return matches

    # ======================================
    # Empty Result
    # ======================================
    @staticmethod
    def _empty_result() -> Dict[str, Any]:
        """
        Standard empty response result.
        """

        return {
            "hallucination_detected": True,
            "hallucination_ratio": 1.0,
            "severity": "high",
            "confidence_penalty": 1.0,
            "verified_claims_count": 0,
            "unverified_claims_count": 0,
            "risky_patterns": [
                "Empty response."
            ]
        }