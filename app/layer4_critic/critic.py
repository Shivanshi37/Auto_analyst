"""
Heuristic critic for generated answers.

Scores an answer on completeness, grounding, hallucination risk,
reasoning, citations and structure, and checks that comparison and
recommendation questions are answered as such.
"""

import re
from typing import Dict, List, Any


class CriticAgent:
    """Evaluates generated answer quality."""

    MIN_RESPONSE_LENGTH = 80

    REQUIRED_SECTIONS = []

    HALLUCINATION_PHRASES = [
        "generally known",
        "typically",
        "usually",
        "widely accepted",
        "it is known that",
        "common knowledge",
        "most experts agree",
        "in most cases"
    ]

    RECOMMENDATION_KEYWORDS = [
        "recommend",
        "suggest",
        "best option",
        "preferred",
        "ideal choice"
    ]

    ADVANTAGE_KEYWORDS = [
        "advantage",
        "benefit",
        "strength",
        "pros"
    ]

    DISADVANTAGE_KEYWORDS = [
        "disadvantage",
        "limitation",
        "weakness",
        "cons"
    ]

    SOURCE_KEYWORDS = [
        "source",
        "references",
        "citations"
    ]

    @classmethod
    def evaluate(
        cls,
        query: str,
        response: str
    ) -> Dict[str, Any]:
        """Evaluate the response to `query` and return the evaluation."""

        issues: List[str] = []

        suggestions: List[str] = []

        scores = {
            "completeness": 1.0,
            "reasoning": 1.0,
            "grounding": 1.0,
            "structure": 1.0
        }

        needs_more_research = False

        response_lower = response.lower()

        if not response.strip():
            return cls._failed_result(
                "Empty response generated."
            )

        if len(response) < cls.MIN_RESPONSE_LENGTH:
            issues.append(
                "Response is short."
            )

            suggestions.append(
                "Consider adding more detail."
            )

            scores["completeness"] -= 0.2

        missing_sections = []

        for section in cls.REQUIRED_SECTIONS:
            if section not in response_lower:
                missing_sections.append(
                    section
                )

        if missing_sections:
            issues.append(
                f"Missing sections: "
                f"{', '.join(missing_sections)}"
            )

            suggestions.append(
                "Return properly structured output."
            )

            scores["structure"] -= 0.4

        has_recommendation = any(
            keyword in response_lower
            for keyword in (
                cls.RECOMMENDATION_KEYWORDS
            )
        )

        if not has_recommendation:
            issues.append(
                "Recommendation missing."
            )

            suggestions.append(
                "Provide a clear recommendation."
            )

            scores["reasoning"] -= 0.2

        comparison_keywords = [
            "vs",
            "compare",
            "difference",
            "better"
        ]

        is_comparison_query = any(
            keyword in query.lower()
            for keyword in comparison_keywords
        )

        if is_comparison_query:
            has_advantages = any(
                keyword in response_lower
                for keyword in (
                    cls.ADVANTAGE_KEYWORDS
                )
            )

            has_disadvantages = any(
                keyword in response_lower
                for keyword in (
                    cls.DISADVANTAGE_KEYWORDS
                )
            )

            if not has_advantages:
                issues.append(
                    "Advantages comparison missing."
                )

                suggestions.append(
                    "Include advantages/pros."
                )

                scores["reasoning"] -= 0.2

            if not has_disadvantages:
                issues.append(
                    "Disadvantages comparison missing."
                )

                suggestions.append(
                    "Include disadvantages/cons."
                )

                scores["reasoning"] -= 0.2

        hallucination_hits = []

        for phrase in (
            cls.HALLUCINATION_PHRASES
        ):
            if phrase in response_lower:
                hallucination_hits.append(
                    phrase
                )

        if hallucination_hits:
            issues.append(
                "Potential hallucination indicators detected."
            )

            suggestions.append(
                "Ensure claims are grounded in retrieved context."
            )

            scores["grounding"] -= 0.5

        has_sources = any(
            keyword in response_lower
            for keyword in (
                cls.SOURCE_KEYWORDS
            )
        )

        if not has_sources:
            issues.append(
                "Sources or citations missing."
            )

            suggestions.append(
                "Include source references."
            )

            scores["grounding"] -= 0.2

        numbers = re.findall(
            r"\d+(?:\.\d+)?",
            response
        )

        if len(numbers) > 10:
            suggestions.append(
                "Verify numeric claims carefully."
            )

        # The prompt tells the model to say this when the documents
        # do not contain the answer. That is a correct answer, so it
        # is reported separately and does not trigger a retry.
        insufficient_context = (
            "could not find sufficient information"
            in response_lower
        )

        uncertainty_phrases = [
            "not enough information",
            "insufficient information",
            "unclear",
            "unknown"
        ]

        if (
            not insufficient_context
            and any(
                phrase in response_lower
                for phrase in uncertainty_phrases
            )
        ):
            needs_more_research = True

        overall_score = round(
            (
                scores["completeness"]
                + scores["reasoning"]
                + scores["grounding"]
                + scores["structure"]
            ) / 4,
            2
        )

        overall_score = max(
            0.0,
            min(1.0, overall_score)
        )

        if overall_score >= 0.85:
            quality = "high"

        elif overall_score >= 0.6:
            quality = "medium"

        else:
            quality = "low"

        return {
            "status": "evaluated",
            "quality": quality,
            "overall_score": overall_score,
            "dimension_scores": scores,
            "issues_found": issues,
            "suggestions": suggestions,
            "needs_more_research": (
                needs_more_research
            ),
            "insufficient_context": (
                insufficient_context
            ),
            "hallucination_risk": (
                "high"
                if hallucination_hits
                else "low"
            ),
            "hallucination_indicators": (
                hallucination_hits
            )
        }

    @staticmethod
    def _failed_result(
        reason: str
    ) -> Dict[str, Any]:
        """Standard failed evaluation."""

        return {
            "status": "failed",
            "quality": "low",
            "overall_score": 0.0,
            "issues_found": [reason],
            "suggestions": [
                "Regenerate response."
            ],
            "needs_more_research": True,
            "hallucination_risk": "unknown"
        }
