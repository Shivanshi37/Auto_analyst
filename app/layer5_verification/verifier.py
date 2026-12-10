"""
verifier.py

Production-grade factual verification agent.

Purpose:
--------
Validates whether generated responses
are grounded in retrieved context.

Responsibilities:
-----------------
1. Detect unsupported claims
2. Evaluate factual grounding
3. Calculate hallucination risk
4. Measure semantic alignment
5. Validate source references
6. Detect speculative language
7. Score verification confidence

Why This Matters:
-----------------
LLMs can generate highly convincing
but unsupported information.

This layer improves:
- trustworthiness
- factual consistency
- hallucination detection
- grounded generation quality
"""

import logging
import os
import re
from typing import Any, Dict, List, Optional

import numpy as np

from app.layer3_rag.embeddings import get_embedding_model
from app.layer5_verification.nli import get_nli_model

logger = logging.getLogger(__name__)


class VerificationAgent:
    """
    Verifies factual consistency
    between response and retrieved context.
    """

    MIN_VERIFICATION_SCORE = 0.65

    HALLUCINATION_INDICATORS = [
        "generally known",
        "typically",
        "usually",
        "widely accepted",
        "it is believed",
        "experts say",
        "most people",
        "common knowledge"
    ]

    SPECULATIVE_WORDS = [
        "might",
        "may",
        "could",
        "possibly",
        "probably",
        "perhaps"
    ]

    MIN_CLAIM_LENGTH = 15

    # ======================================
    # Verification method
    # ======================================
    # "nli"     entailment model (default)
    # "overlap" word overlap, kept as the baseline to compare against
    DEFAULT_METHOD = os.getenv("VERIFIER", "nli").lower()

    # A claim is verified when some passage entails it with at least
    # this probability, and partially verified above the lower bar.
    # Chosen on the labelled set in eval/ (see eval/README.md).
    NLI_VERIFIED_THRESHOLD = 0.5
    NLI_PARTIAL_THRESHOLD = 0.2

    # A claim is flagged as contradicted when a passage contradicts
    # it with at least this probability and none entails it.
    NLI_CONTRADICTION_THRESHOLD = 0.8

    # What the NLI model is given as the premise:
    #   "hybrid"    a short window first, then whole chunks for the
    #               claims the window did not confirm (default)
    #   "window"    a few neighbouring sentences
    #   "passage"   a whole retrieved chunk (needs a model trained on
    #               long premises; the default model is)
    #   "sentence"  single sentences of the chunks (for models
    #               trained on single-sentence premises)
    NLI_PREMISE = os.getenv("NLI_PREMISE", "hybrid").lower()

    # Each claim is checked against the premises most similar to it,
    # not against everything that was retrieved.
    NLI_PREMISES_PER_CLAIM = {"passage": 3, "window": 3, "sentence": 4}

    # Sentences per premise when NLI_PREMISE is "window".
    NLI_WINDOW_SENTENCES = 3

    # ======================================
    # Main Verification
    # ======================================
    @classmethod
    def verify(
        cls,
        response: str,
        retrieved_context: str,
        context_chunks: Optional[List[str]] = None,
        method: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Verify generated response.

        `context_chunks` are the retrieved passages as separate
        strings; the NLI method needs them individually. `method`
        overrides the default ("nli" or "overlap").

        Args:
            response:
                Generated LLM response

            retrieved_context:
                Retrieved RAG context

        Returns:
            Verification metrics
        """

        # ==================================
        # Input Validation
        # ==================================
        if not response.strip():

            return cls._failed_result(
                "Empty response."
            )

        if not retrieved_context.strip():

            return cls._failed_result(
                "Empty retrieved context."
            )

        # ==================================
        # Normalize Text
        # ==================================
        response_lower = response.lower()

        context_lower = (
            retrieved_context.lower()
        )

        # ==================================
        # Extract Claims
        # ==================================
        claims = cls._extract_claims(
            response
        )

        verified_claims = []

        unverified_claims = []

        partially_verified_claims = []

        # ==================================
        # Verify Claims
        # ==================================
        method = (method or cls.DEFAULT_METHOD)

        contradicted_claims = []

        if method == "nli" and context_chunks:

            statuses, contradicted_claims = cls._verify_claims_nli(
                claims=claims,
                chunks=context_chunks
            )

        else:

            method = "overlap"

            statuses = [
                cls._verify_claim(
                    claim=claim,
                    context=context_lower
                )
                for claim in claims
            ]

        for claim, verification_result in zip(claims, statuses):

            if verification_result == (
                "verified"
            ):

                verified_claims.append(
                    claim
                )

            elif verification_result == (
                "partial"
            ):

                partially_verified_claims.append(
                    claim
                )

            else:

                unverified_claims.append(
                    claim
                )

        # ==================================
        # Verification Score
        # ==================================
        total_claims = len(claims)

        if total_claims == 0:

            verification_score = 0.0

        else:

            verification_score = (
                (
                    len(verified_claims)
                    +
                    (
                        len(
                            partially_verified_claims
                        ) * 0.5
                    )
                )
                /
                total_claims
            )

        verification_score = round(
            verification_score,
            2
        )

        # ==================================
        # Hallucination Risk
        # ==================================
        hallucination_risk = (
            cls._calculate_hallucination_risk(
                response_lower=response_lower,
                verification_score=(
                    verification_score
                ),
                unverified_claims=(
                    unverified_claims
                )
            )
        )

        # ==================================
        # Speculative Language Detection
        # ==================================
        speculative_phrases = [
            word
            for word in (
                cls.SPECULATIVE_WORDS
            )
            if word in response_lower
        ]

        # ==================================
        # Source Reference Validation
        # ==================================
        source_reference_score = (
            cls._validate_sources(
                response_lower
            )
        )

        # ==================================
        # Final Pass/Fail
        # ==================================
        verification_passed = (
            verification_score
            >= cls.MIN_VERIFICATION_SCORE
        )

        # ==================================
        # Confidence Level
        # ==================================
        confidence = (
            cls._determine_confidence(
                verification_score
            )
        )

        # ==================================
        # Final Result
        # ==================================
        return {
            "status": (
                "verified"
                if verification_passed
                else "verification_failed"
            ),

            "verification_passed": (
                verification_passed
            ),

            "verification_score": (
                verification_score
            ),

            "confidence": confidence,

            "hallucination_risk": (
                hallucination_risk
            ),

            "source_reference_score": (
                source_reference_score
            ),

            "verified_claims": (
                verified_claims
            ),

            "partially_verified_claims": (
                partially_verified_claims
            ),

            "unverified_claims": (
                unverified_claims
            ),

            "speculative_language_detected": (
                speculative_phrases
            ),

            "contradicted_claims": (
                contradicted_claims
            ),
            "verification_method": method,
            "total_claims": total_claims
        }

    # ======================================
    # Claim Extraction
    # ======================================
    @classmethod
    def _extract_claims(
        cls,
        response: str
    ) -> List[str]:
        """
        Extract meaningful claims.
        """

        claims = []

        for line in response.splitlines():

            line = line.strip()

            # Headings ("## Summary") and labels ("Key points:")
            # are structure, not claims.
            if (
                not line
                or line.startswith("#")
                or line.endswith(":")
            ):
                continue

            # Drop list markers and markdown emphasis.
            line = re.sub(r"^([-*•]|\d+[.)])\s+", "", line)
            line = re.sub(r"[*_`]+", "", line)

            # Split on sentence ends, but not inside "e.g." or "3.5".
            for sentence in re.split(
                r"(?<=[.!?])\s+(?=[A-Z0-9\"'(])",
                line
            ):

                sentence = sentence.strip()

                if len(sentence) >= cls.MIN_CLAIM_LENGTH:
                    claims.append(sentence)

        return claims

    # ======================================
    # Claim Verification
    # ======================================
    @classmethod
    def _verify_claims_nli(
        cls,
        claims: List[str],
        chunks: List[str]
    ):
        """
        Check each claim against the retrieved passages with an
        entailment model.

        For each claim:
            1. pick the retrieved passages most similar to it;
            2. ask the NLI model whether each one entails it;
            3. keep the best entailment score.

        Returns (statuses, contradicted_claims) where each status is
        "verified", "partial" or "unverified".
        """

        if not claims:
            return [], []

        best_entailment, best_contradiction = cls._nli_scores(
            claims=claims,
            chunks=chunks
        )

        statuses = []
        contradicted = []

        for index, claim in enumerate(claims):

            if (
                best_entailment[index]
                >= cls.NLI_VERIFIED_THRESHOLD
            ):
                statuses.append("verified")

            elif (
                best_contradiction[index]
                >= cls.NLI_CONTRADICTION_THRESHOLD
            ):
                statuses.append("unverified")
                contradicted.append(claim)

            elif (
                best_entailment[index]
                >= cls.NLI_PARTIAL_THRESHOLD
            ):
                statuses.append("partial")

            else:
                statuses.append("unverified")

        return statuses, contradicted

    @classmethod
    def _nli_scores(
        cls,
        claims: List[str],
        chunks: List[str],
        premise: Optional[str] = None,
        model_name: Optional[str] = None
    ):
        """
        Best entailment and contradiction probability for each claim.

        Each claim is compared with the premises most similar to it
        (by embedding), and the best score is kept. A premise is a
        whole chunk or a single sentence, see NLI_PREMISE.
        """

        premise = premise or cls.NLI_PREMISE

        best_entailment = [0.0] * len(claims)
        best_contradiction = [0.0] * len(claims)

        if premise == "hybrid":

            # Cheap pass first: one short window per claim. Claims it
            # confirms are done. The rest are checked against whole
            # chunks, which is slower but sees evidence spread over
            # more sentences than a window holds.
            stages = [("window", 1), ("passage", None)]

        else:

            stages = [(premise, None)]

        for kind, limit in stages:

            pending = [
                index
                for index in range(len(claims))
                if best_entailment[index]
                < cls.NLI_VERIFIED_THRESHOLD
            ]

            if not pending:
                break

            cls._score_against(
                claims=claims,
                pending=pending,
                premises=cls._build_premises(chunks, kind),
                per_claim=(
                    limit
                    or cls.NLI_PREMISES_PER_CLAIM.get(kind, 3)
                ),
                best_entailment=best_entailment,
                best_contradiction=best_contradiction,
                model_name=model_name
            )

        return best_entailment, best_contradiction

    @classmethod
    def _build_premises(
        cls,
        chunks: List[str],
        kind: str
    ) -> List[str]:
        """Turn chunks into premises of the given kind."""

        if kind == "sentence":

            premises = []

            for chunk in chunks:
                premises.extend(cls._split_sentences(chunk))

            return premises

        if kind == "window":

            # Overlapping runs of neighbouring sentences: some
            # context for the model, far fewer tokens than a chunk.
            premises = []

            size = cls.NLI_WINDOW_SENTENCES

            for chunk in chunks:

                sentences = cls._split_sentences(chunk)

                for start in range(
                    max(1, len(sentences) - size + 1)
                ):
                    window = " ".join(
                        sentences[start:start + size]
                    )

                    if window:
                        premises.append(window)

            return premises

        return [
            " ".join(chunk.split())
            for chunk in chunks
            if chunk.strip()
        ]

    @classmethod
    def _score_against(
        cls,
        claims: List[str],
        pending: List[int],
        premises: List[str],
        per_claim: int,
        best_entailment: List[float],
        best_contradiction: List[float],
        model_name: Optional[str] = None
    ) -> None:
        """
        Score the pending claims against their most similar premises
        and update the best scores in place.
        """

        if not premises:
            return

        embedder = get_embedding_model()

        premise_vectors = np.array(
            embedder.generate_embeddings(premises)
        )

        claim_vectors = np.array(
            embedder.generate_embeddings(
                [claims[index] for index in pending]
            )
        )

        # Embeddings are normalised, so the dot product is the
        # cosine similarity.
        similarity = claim_vectors @ premise_vectors.T

        # Premises for each pending claim, most similar first.
        ranked = {
            index: list(np.argsort(-similarity[row])[:per_claim])
            for row, index in enumerate(pending)
        }

        model = get_nli_model(model_name)

        def score_round(pairs, owners):

            for owner, score in zip(owners, model.score(pairs)):

                best_entailment[owner] = max(
                    best_entailment[owner],
                    score.get("entailment", 0.0)
                )

                best_contradiction[owner] = max(
                    best_contradiction[owner],
                    score.get("contradiction", 0.0)
                )

        # Round 1: each claim against its single most similar
        # premise. Most supported claims are settled here.
        score_round(
            [
                (premises[ranked[index][0]], claims[index])
                for index in pending
            ],
            pending
        )

        # Round 2: only claims that are still unverified are checked
        # against their remaining premises. This avoids running the
        # model on premises that cannot change the outcome.
        pairs = []
        owners = []

        for index in pending:

            if best_entailment[index] >= cls.NLI_VERIFIED_THRESHOLD:
                continue

            for premise_index in ranked[index][1:]:
                pairs.append((premises[premise_index], claims[index]))
                owners.append(index)

        score_round(pairs, owners)

    @classmethod
    def _split_sentences(cls, text: str) -> List[str]:
        """Split a passage into sentences long enough to be a premise."""

        text = " ".join(text.split())

        return [
            sentence.strip()
            for sentence in re.split(
                r"(?<=[.!?])\s+(?=[A-Z0-9\"'(\[])",
                text
            )
            if len(sentence.strip()) >= cls.MIN_CLAIM_LENGTH
        ]

    @staticmethod
    def _verify_claim(
        claim: str,
        context: str
    ) -> str:
        """
        Verify individual claim.

        Returns:
            verified
            partial
            unverified
        """

        claim_lower = claim.lower()

        # Exact substring match
        if claim_lower in context:

            return "verified"

        # Partial keyword overlap
        claim_words = set(
            claim_lower.split()
        )

        context_words = set(
            context.split()
        )

        overlap = len(
            claim_words.intersection(
                context_words
            )
        )

        overlap_ratio = (
            overlap /
            max(len(claim_words), 1)
        )

        if overlap_ratio >= 0.7:

            return "verified"

        elif overlap_ratio >= 0.4:

            return "partial"

        return "unverified"

    # ======================================
    # Hallucination Risk
    # ======================================
    @classmethod
    def _calculate_hallucination_risk(
        cls,
        response_lower: str,
        verification_score: float,
        unverified_claims: List[str]
    ) -> str:
        """
        Determine hallucination risk.
        """

        hallucination_hits = sum(
            phrase in response_lower
            for phrase in (
                cls.HALLUCINATION_INDICATORS
            )
        )

        if (
            verification_score < 0.4
            or len(unverified_claims) >= 3
            or hallucination_hits >= 2
        ):

            return "high"

        elif (
            verification_score < 0.7
            or hallucination_hits >= 1
        ):

            return "medium"

        return "low"

    # ======================================
    # Source Validation
    # ======================================
    @staticmethod
    def _validate_sources(
        response_lower: str
    ) -> float:
        """
        Validate source references.
        """

        source_patterns = [
            "source:",
            "references:",
            "citation",
            "[source]",
            "[1]"
        ]

        matches = sum(
            pattern in response_lower
            for pattern in source_patterns
        )

        return round(
            min(matches / 3, 1.0),
            2
        )

    # ======================================
    # Confidence
    # ======================================
    @staticmethod
    def _determine_confidence(
        verification_score: float
    ) -> str:
        """
        Convert numeric score
        into confidence label.
        """

        if verification_score >= 0.85:

            return "high"

        elif verification_score >= 0.65:

            return "medium"

        return "low"

    # ======================================
    # Failure Result
    # ======================================
    @staticmethod
    def _failed_result(
        reason: str
    ) -> Dict[str, Any]:
        """
        Standard failed result.
        """

        return {
            "status": "verification_failed",
            "verification_passed": False,
            "verification_score": 0.0,
            "confidence": "low",
            "hallucination_risk": "high",
            "verified_claims": [],
            "partially_verified_claims": [],
            "unverified_claims": [reason],
            "total_claims": 0
        }