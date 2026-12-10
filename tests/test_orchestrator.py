import pytest

from app.layer6_orchestrator.orchestrator import Orchestrator
from app.llm.llm_factory import LLMError

from tests.conftest import FakeLLM

POLICY = (
    "Refunds are issued within 14 days of the returned item reaching the warehouse. "
    "Refunds go back to the original payment method. "
    "Items must be returned unused and in their original packaging."
)

# Repeats the source wording, so the word-overlap verifier accepts it.
GROUNDED = (
    "Refunds are issued within 14 days of the returned item reaching the warehouse. "
    "Refunds go back to the original payment method."
)

# Shares almost no words with the source, so verification fails.
UNGROUNDED = (
    "Customers always receive triple compensation plus lifetime vouchers immediately. "
    "Executives personally telephone every buyer beforehand."
)


class RecordingRetriever:
    """Wraps the real retriever and records the top_k of each call."""

    def __init__(self):
        from app.layer3_rag.layer3a_retriever import Retriever

        self._retriever = Retriever()
        self.top_k_calls = []

    def retrieve(self, query, top_k=3):
        self.top_k_calls.append(top_k)
        return self._retriever.retrieve(query, top_k=top_k)


@pytest.fixture
def pipeline(ingest):
    ingest("policy.txt", POLICY)

    def _build(llm):
        orchestrator = Orchestrator()
        orchestrator.generator.llm_client = llm
        orchestrator.retriever = RecordingRetriever()
        return orchestrator

    return _build


def test_grounded_answer_passes_first_time(pipeline):
    llm = FakeLLM([GROUNDED])
    orchestrator = pipeline(llm)

    result = orchestrator.execute("How long do refunds take?", verification_mode="soft")

    assert result["status"] == "success"
    assert result["metrics_result"]["retry_count"] == 0
    assert len(llm.calls) == 1
    assert result["final_decision"]["generated_response"] == GROUNDED


def test_response_lists_the_chunks_the_answer_used(pipeline):
    result = pipeline(FakeLLM([GROUNDED])).execute(
        "How long do refunds take?", verification_mode="soft"
    )

    sources = result["retrieved_sources"]

    assert sources[0]["source"] == "policy.txt"
    assert "Refunds are issued" in sources[0]["text"]
    assert 0.0 < sources[0]["score"] <= 1.0


def test_one_confidence_score_everywhere(pipeline):
    result = pipeline(FakeLLM([GROUNDED])).execute(
        "How long do refunds take?", verification_mode="soft"
    )

    assert (
        result["final_decision"]["confidence_score"]
        == result["confidence_result"]["confidence_score"]
        == result["metrics_result"]["confidence_score"]
    )


def test_single_document_does_not_claim_source_agreement(pipeline):
    result = pipeline(FakeLLM([GROUNDED])).execute(
        "How long do refunds take?", verification_mode="soft"
    )

    assert result["final_decision"]["source_summary"]["agreement_score"] is None
    assert "source_agreement" in result["confidence_result"]["excluded_components"]


def test_retry_widens_retrieval_and_recovers(pipeline):
    llm = FakeLLM([UNGROUNDED, GROUNDED])
    orchestrator = pipeline(llm)

    result = orchestrator.execute("How long do refunds take?", verification_mode="hard")

    assert result["status"] == "success"
    assert result["metrics_result"]["retry_count"] == 1
    assert orchestrator.retriever.top_k_calls == [3, 5]
    assert result["final_decision"]["generated_response"] == GROUNDED
    # The trace describes the final attempt only.
    assert result["execution_trace"].count("retrieval_completed") == 1
    # Step timings cover both attempts, so they add up to the request.
    assert result["metrics_result"]["step_timings"]["generation"]["runs"] == 2
    assert result["metrics_result"]["step_timings"]["planning"]["runs"] == 1


def test_exhausted_retries_return_the_answer_unapproved(pipeline):
    llm = FakeLLM([UNGROUNDED])
    orchestrator = pipeline(llm)

    result = orchestrator.execute("How long do refunds take?", verification_mode="hard")

    assert orchestrator.retriever.top_k_calls == [3, 5, 7, 9]
    assert len(llm.calls) == 4
    assert result["status"] == "success"
    assert result["final_decision"]["approved"] is False
    assert result["final_decision"]["generated_response"] == UNGROUNDED


def test_honest_not_found_answer_is_not_retried(pipeline):
    llm = FakeLLM(
        ["I could not find sufficient information in the retrieved documents."]
    )

    result = pipeline(llm).execute(
        "What is the CEO's salary?", verification_mode="hard"
    )

    assert len(llm.calls) == 1
    assert result["metrics_result"]["retry_count"] == 0


def test_honest_not_found_answer_is_not_scored_as_a_hallucination(pipeline):
    llm = FakeLLM(
        ["I could not find sufficient information in the retrieved documents."]
    )

    result = pipeline(llm).execute(
        "What is the CEO's salary?", verification_mode="hard"
    )

    decision = result["final_decision"]

    assert result["status"] == "success"
    assert decision["final_status"] == "no_answer"
    assert decision["answered"] is False
    # Neither approved nor rejected, and no trust scores are claimed.
    assert "approved" not in decision
    assert decision["decision_breakdown"]["hallucination_ratio"] is None
    assert decision["decision_breakdown"]["verification_score"] is None
    assert decision["verification_summary"]["unverified_claims"] == []
    assert result["confidence_result"]["confidence_score"] is None
    assert "reliability_grade" not in result["confidence_result"]
    assert result["metrics_result"]["hallucination_risk"] is None
    assert result["metrics_result"]["pipeline_health"] == "healthy"


def test_verification_is_skipped_for_a_not_found_answer(pipeline):
    llm = FakeLLM(
        ["I could not find sufficient information in the retrieved documents."]
    )

    result = pipeline(llm).execute(
        "What is the CEO's salary?", verification_mode="hard"
    )

    assert "verification_completed" not in result["execution_trace"]
    assert result["execution_trace"][-1] == "no_answer_returned"
    assert "verification" not in result["metrics_result"]["step_timings"]


def test_llm_outage_fails_once_without_an_answer(pipeline):
    llm = FakeLLM(error=LLMError("provider down"))

    result = pipeline(llm).execute(
        "How long do refunds take?", verification_mode="hard"
    )

    assert result["status"] == "failed"
    assert "provider down" in result["message"]
    assert "final_decision" not in result
    # The pipeline is not re-run on a provider failure.
    assert len(llm.calls) == 1


def test_empty_index_fails_with_a_clear_message(vector_store):
    orchestrator = Orchestrator()
    llm = FakeLLM()
    orchestrator.generator.llm_client = llm

    result = orchestrator.execute("How long do refunds take?")

    assert result["status"] == "failed"
    assert "Upload a document" in result["message"]
    assert llm.calls == []


def test_history_reaches_the_llm(pipeline):
    llm = FakeLLM([GROUNDED])

    pipeline(llm).execute(
        "And how are they paid?",
        verification_mode="soft",
        messages=[
            {"role": "user", "content": "How long do refunds take?"},
            {"role": "assistant", "content": "Fourteen days."},
        ],
    )

    assert [m["role"] for m in llm.calls[0]] == ["system", "user", "assistant", "user"]


def test_graph_has_the_retry_loop(vector_store):
    edges = {
        (edge.source, edge.target) for edge in Orchestrator().graph.get_graph().edges
    }

    # A rejected answer goes back to retrieval; an accepted one ends.
    assert ("assess", "widen_search") in edges
    assert ("widen_search", "retrieve") in edges
    assert ("assess", "decide") in edges
    assert ("decide", "__end__") in edges


def test_unexpected_node_error_fails_without_raising(pipeline):
    orchestrator = pipeline(FakeLLM([GROUNDED]))

    class BrokenRetriever:
        def retrieve(self, query, top_k=3):
            raise RuntimeError("vector store unavailable")

    orchestrator.retriever = BrokenRetriever()

    result = orchestrator.execute("How long do refunds take?", verification_mode="soft")

    assert result["status"] == "failed"
    assert "vector store unavailable" in result["message"]


def test_off_topic_question_is_a_no_answer_without_an_llm_call(pipeline, monkeypatch):
    from app.layer3_rag.layer3a_retriever import Retriever

    monkeypatch.setattr(Retriever, "MIN_RELEVANCE", 0.25)

    llm = FakeLLM([GROUNDED])

    result = pipeline(llm).execute("boiling point of ethanol", verification_mode="hard")

    assert result["status"] == "success"
    assert result["final_decision"]["final_status"] == "no_answer"
    assert result["retrieved_sources"] == []
    assert llm.calls == []
    assert "generation_completed" not in result["execution_trace"]


# State reducer and runtime context


def test_trace_entries_are_appended_by_the_reducer(pipeline):
    result = pipeline(FakeLLM([GROUNDED])).execute(
        "How long do refunds take?", verification_mode="soft"
    )

    # Each node returns only its own entries; the reducer puts them
    # in the order the nodes ran, with nothing repeated.
    assert result["execution_trace"] == [
        "planning_completed",
        "retrieval_completed",
        "context_built",
        "generation_completed",
        "critic_completed",
        "quality_scored",
        "verification_completed",
        "hallucination_checked",
        "triangulation_completed",
        "strategy_completed",
        "confidence_calculated",
        "decision_completed",
    ]


def test_trace_is_reset_for_each_attempt(pipeline):
    first = pipeline(FakeLLM([GROUNDED])).execute(
        "How long do refunds take?", verification_mode="hard"
    )
    retried = pipeline(FakeLLM([UNGROUNDED, UNGROUNDED, GROUNDED])).execute(
        "How long do refunds take?", verification_mode="hard"
    )

    assert retried["metrics_result"]["retry_count"] == 2
    # Two rejected attempts leave no entries behind: the trace is the
    # same as for an answer accepted first time.
    assert retried["execution_trace"] == first["execution_trace"]


def test_trace_state_field_declares_the_reducer():
    import operator
    from typing import get_type_hints

    from app.layer6_orchestrator.orchestrator import PipelineState

    hint = get_type_hints(PipelineState, include_extras=True)["execution_trace"]

    assert hint.__metadata__ == (operator.add,)


def test_request_objects_travel_as_runtime_context(pipeline, monkeypatch):
    from app.layer6_orchestrator.orchestrator import PipelineContext

    orchestrator = pipeline(FakeLLM([GROUNDED, GROUNDED]))
    seen = []
    original = orchestrator.graph.invoke

    def recording_invoke(state, config=None, **kwargs):
        seen.append((config, kwargs.get("context")))
        return original(state, config=config, **kwargs)

    monkeypatch.setattr(orchestrator.graph, "invoke", recording_invoke)

    first = orchestrator.execute("How long do refunds take?", verification_mode="soft")
    second = orchestrator.execute("How long do refunds take?", verification_mode="soft")

    (config_a, context_a), (config_b, context_b) = seen

    # Nothing request-specific is left in the run config.
    assert "configurable" not in config_a
    assert isinstance(context_a, PipelineContext)
    # One compiled graph, a separate collector and query id per run.
    assert context_a.metrics is not context_b.metrics
    assert context_a.query_id == first["query_id"] != second["query_id"]
    assert context_b.query_id == second["query_id"]
    assert first["metrics_result"]["step_timings"]["generation"]["runs"] == 1
    assert second["metrics_result"]["step_timings"]["generation"]["runs"] == 1


def test_concurrent_runs_keep_their_own_metrics(pipeline):
    from concurrent.futures import ThreadPoolExecutor

    orchestrator = pipeline(FakeLLM([GROUNDED] * 8))

    def run(_):
        return orchestrator.execute(
            "How long do refunds take?", verification_mode="soft"
        )

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(run, range(8)))

    assert len({result["query_id"] for result in results}) == 8

    for result in results:
        assert result["status"] == "success"
        # A shared collector would count other requests' steps here.
        timings = result["metrics_result"]["step_timings"]
        assert all(step["runs"] == 1 for step in timings.values())
