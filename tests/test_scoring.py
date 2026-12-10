from app.layer4_critic.critic import CriticAgent
from app.layer5_verification.source_triangulator import SourceTriangulator
from app.layer7_decision.confidence_calculator import ConfidenceCalculator
from app.layer7_decision.decision_maker import DecisionMaker

QUALITY = {"final_quality_score": 0.8}
VERIFICATION = {"verification_score": 0.6, "verification_passed": True}
HALLUCINATION = {"hallucination_ratio": 0.0, "severity": "low"}
STRATEGY = {"passed": True, "status": "approved"}

REFUND_A = (
    "Refunds are issued within 14 days of the return being received by the warehouse."
)
REFUND_B = "The warehouse issues refunds within 14 days of receiving the returned item."
SHIPPING = "Standard shipping takes five business days and is free above fifty dollars."


def test_chunks_of_one_file_are_one_source():
    result = SourceTriangulator.triangulate(
        [
            {"text": REFUND_A, "source": "policy.pdf"},
            {"text": REFUND_B, "source": "policy.pdf"},
            {"text": SHIPPING, "source": "policy.pdf"},
        ]
    )

    assert result["status"] == "single_source"
    assert result["unique_sources"] == 1
    assert result["total_chunks"] == 3
    assert result["agreement_measurable"] is False
    # Not measurable must not be reported as perfect agreement.
    assert result["agreement_score"] is None


def test_two_files_are_compared():
    result = SourceTriangulator.triangulate(
        [
            {"text": REFUND_A, "source": "policy.pdf"},
            {"text": REFUND_B, "source": "faq.txt"},
        ]
    )

    assert result["agreement_measurable"] is True
    assert result["unique_sources"] == 2
    assert len(result["pairwise_analysis"]) == 1
    assert {
        result["pairwise_analysis"][0]["source_a"],
        result["pairwise_analysis"][0]["source_b"],
    } == {"policy.pdf", "faq.txt"}


def test_unmeasured_components_are_left_out_of_confidence():
    single = SourceTriangulator.triangulate(
        [{"text": REFUND_A, "source": "policy.pdf"}]
    )

    result = ConfidenceCalculator.calculate(
        quality_result=QUALITY,
        verification_result=VERIFICATION,
        hallucination_result=HALLUCINATION,
        triangulation_result=single,
        strategy_result=STRATEGY,
        average_retrieval_score=None,
    )

    # Remaining weights: quality .25, verification .25,
    # hallucination .15, strategy .10 (sum .75).
    expected = (0.8 * 0.25 + 0.6 * 0.25 + 1.0 * 0.15 + 1.0 * 0.10) / 0.75

    assert result["confidence_score"] == round(expected, 2)
    assert set(result["excluded_components"]) == {"source_agreement", "retrieval_score"}


def test_retrieval_similarity_feeds_confidence():
    triangulation = {"agreement_measurable": True, "agreement_score": 1.0}

    def confidence(similarity):
        return ConfidenceCalculator.calculate(
            quality_result=QUALITY,
            verification_result=VERIFICATION,
            hallucination_result=HALLUCINATION,
            triangulation_result=triangulation,
            strategy_result=STRATEGY,
            average_retrieval_score=similarity,
        )["confidence_score"]

    assert confidence(0.9) > confidence(0.1)


def test_decision_uses_the_calculators_confidence():
    confidence = {"confidence_score": 0.42}

    decision = DecisionMaker.make_decision(
        query="q",
        generated_response="answer",
        quality_result=QUALITY,
        verification_result=VERIFICATION,
        hallucination_result=HALLUCINATION,
        strategy_result=STRATEGY,
        triangulation_result={"trust_score": None},
        confidence_result=confidence,
    )

    assert decision["confidence_score"] == 0.42
    # 0.42 is below the 0.5 approval bar.
    assert decision["approved"] is False
    assert "not measured" in decision["explainability_summary"]


def test_critic_counts_numbers():
    # Regression: the pattern was double-escaped and matched nothing.
    response = " ".join(f"Value {n} was recorded." for n in range(12))
    result = CriticAgent.evaluate(query="list the values", response=response)

    assert "Verify numeric claims carefully." in result["suggestions"]


def test_honest_not_found_answer_does_not_request_retry():
    result = CriticAgent.evaluate(
        query="What is the CEO's salary?",
        response="I could not find sufficient information in the retrieved documents.",
    )

    assert result["insufficient_context"] is True
    assert result["needs_more_research"] is False


def test_partially_verified_claims_count_in_hallucination_ratio():
    from app.layer5_verification.hallucination_detector import HallucinationDetector

    # Regression: with no fully verified claim the ratio was always 1.0,
    # which marked every paraphrased answer as high hallucination risk.
    result = HallucinationDetector.detect(
        response="Refunds take two weeks. They go to the original card. Unused items only.",
        verified_claims=[],
        unverified_claims=["Unused items only"],
        partially_verified_claims=[
            "Refunds take two weeks",
            "They go to the original card",
        ],
    )

    assert result["hallucination_ratio"] == 0.33


def test_unrelated_documents_are_not_reported_as_conflict():
    result = SourceTriangulator.triangulate(
        [
            {"text": REFUND_A, "source": "policy.pdf"},
            {
                "text": "Photosynthesis converts sunlight, water and carbon dioxide into glucose.",
                "source": "biology.pdf",
            },
        ]
    )

    assert result["status"] == "unrelated_sources"
    assert result["agreement_measurable"] is False
    assert result["conflict_score"] is None
    assert result["agreement_score"] is None


def test_claims_skip_headings_and_keep_abbreviations_whole():
    from app.layer5_verification.verifier import VerificationAgent

    response = (
        "## Summary\n"
        "- **Refunds** take 14 days, e.g. for unused items. They go to the card.\n"
        "Key points:\n"
        "1. Version 3.5 is supported.\n"
    )

    assert VerificationAgent._extract_claims(response) == [
        "Refunds take 14 days, e.g. for unused items.",
        "They go to the card.",
        "Version 3.5 is supported.",
    ]


def test_nli_and_overlap_methods_are_both_available():
    from app.layer5_verification.verifier import VerificationAgent

    answer = "Refunds are issued within 14 days of the return being received by the warehouse."

    nli_result = VerificationAgent.verify(
        response=answer, retrieved_context=REFUND_A, context_chunks=[REFUND_A]
    )
    overlap_result = VerificationAgent.verify(
        response=answer, retrieved_context=REFUND_A, method="overlap"
    )

    assert nli_result["verification_method"] == "nli"
    assert overlap_result["verification_method"] == "overlap"
    assert nli_result["verified_claims"] == [answer]


def test_claim_is_checked_against_single_sentences():
    from app.layer5_verification.verifier import VerificationAgent

    passage = REFUND_A + " " + SHIPPING

    assert VerificationAgent._split_sentences(passage) == [REFUND_A, SHIPPING]


def test_step_timings_are_safe_to_record_from_parallel_threads():
    from concurrent.futures import ThreadPoolExecutor

    from app.layer8_observability.metrics import MetricsCollector

    metrics = MetricsCollector()

    def record(index):
        name = f"step_{index % 4}"
        metrics.start_step(name)
        metrics.stop_step(name)
        metrics.add_event("tick", {"index": index})

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(record, range(200)))

    assert len(metrics.pipeline_events) == 200
    assert set(metrics.step_timings) == {"step_0", "step_1", "step_2", "step_3"}
