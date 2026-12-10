"""
no_answer.py

Result for an honest "the documents do not cover this" reply.

Such a reply makes no factual claims, so there is nothing to verify.
Scoring it like an answer produced "hallucination ratio 100%, grade F",
which reads as if the system had made something up when it had in
fact declined to. This module reports it as what it is: no answer,
with no trust scores.
"""

from typing import Any, Dict, Tuple

NO_ANSWER_STATUS = "no_answer"

RECOMMENDATION = (
    "The indexed documents do not contain an answer to this question. "
    "Try rephrasing it, or upload a document that covers the topic."
)

EXPLANATION = (
    "No answer was given, so no claims were made and nothing was "
    "verified. Quality, verification and hallucination scores do "
    "not apply."
)


def build_no_answer(
    query: str,
    generated_response: str
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """
    Return (final_decision, confidence_result) for a no-answer reply.

    Scores that do not apply are None. `approved`, `trust_level` and
    the grade are left out: the reply was neither approved nor
    rejected.
    """

    final_decision = {
        "query": query,
        "final_status": NO_ANSWER_STATUS,
        "answered": False,
        "generated_response": generated_response,
        "recommendation": RECOMMENDATION,
        "explainability_summary": EXPLANATION,
        "decision_breakdown": {
            "quality_score": None,
            "verification_score": None,
            "hallucination_ratio": None,
            "triangulation_score": None,
            "strategy_passed": None
        },
        "verification_summary": {
            "verification_passed": None,
            "verified_claims": [],
            "partially_verified_claims": [],
            "unverified_claims": []
        },
        "hallucination_summary": {
            "severity": None,
            "risky_patterns": [],
            "suspicious_statistics": []
        },
        "source_summary": {
            "agreement_score": None,
            "conflict_score": None,
            "source_diversity_score": None
        }
    }

    confidence_result = {
        "confidence_score": None,
        "trust_summary": "Not applicable: no answer was given.",
        "calibration_analysis": {"warnings": []}
    }

    return final_decision, confidence_result


def clear_answer_metrics(metrics_result: Dict[str, Any]) -> Dict[str, Any]:
    """
    Remove answer scores from the run metrics of a no-answer reply.

    The pipeline worked as intended, so its health is not degraded.
    """

    metrics_result = dict(metrics_result)

    metrics_result["verification_score"] = None
    metrics_result["confidence_score"] = None
    metrics_result["hallucination_risk"] = None
    metrics_result["pipeline_health"] = "healthy"

    return metrics_result
