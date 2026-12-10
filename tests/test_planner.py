import pytest

from app.layer2_planner.planner import PlannerAgent
from app.layer6_orchestrator.orchestrator import Orchestrator
from app.layer3_rag.layer3a_retriever import Retriever

from tests.conftest import FakeLLM


@pytest.mark.parametrize(
    "query",
    [
        "ok now give me summary of this research paper and what it finds out",
        "just tell me what was in the pdf",
        "Summarize the document",
        "What is this paper about?",
        "What are the main findings?",
        "tl;dr",
        "if i want to read this research paper on the perspective of the i am giving "
        "an interview what points and what things i should learn and read carefully "
        "in this reasearch paper",
        "what should I study from my pdf for the exam",
        "important topics in the uploaded document",
    ],
)
def test_whole_document_questions_use_overview_retrieval(query):
    plan = PlannerAgent.generate_plan(query)

    assert plan["retrieval_strategy"] == PlannerAgent.DOCUMENT_OVERVIEW


@pytest.mark.parametrize(
    "query",
    [
        "How long do refunds take?",
        "What is retrieval-augmented generation?",
        "Compare express and standard shipping",
        "What block size does this paper use for the Higgs experiment?",
        "What are the important points about refunds?",
    ],
)
def test_fact_questions_use_passage_search(query):
    plan = PlannerAgent.generate_plan(query)

    assert plan["retrieval_strategy"] == PlannerAgent.PASSAGE_SEARCH


def make_chunks(count):
    return [
        {"document": f"chunk {n}", "metadata": {"chunk_number": n}}
        for n in range(count)
    ]


def test_sampling_covers_start_middle_and_end():
    picked = Retriever._sample_across(make_chunks(40), max_chunks=8)
    numbers = [chunk["metadata"]["chunk_number"] for chunk in picked]

    assert len(numbers) == 8
    assert numbers[:3] == [0, 1, 2]
    assert numbers[-1] == 39
    assert numbers == sorted(numbers)
    # The middle picks are spread out, not bunched together.
    assert all(b - a >= 5 for a, b in zip(numbers[2:-1], numbers[3:-1]))


def test_short_document_is_returned_whole():
    assert len(Retriever._sample_across(make_chunks(5), max_chunks=8)) == 5


def test_reference_lists_are_recognised():
    references = (
        "[12] A. Author, Title of paper, 2020. [13] B. Writer, Another title, 2021. "
        "[14] C. Person, Third title, 2019."
    )
    prose = "The study [12] enrolled 240 students and found an 18 percent improvement."

    assert Retriever._looks_like_references(references) is True
    assert Retriever._looks_like_references(prose) is False


PAPER = " ".join(
    f"Section {n} explains finding number {n} of the campus game study in detail."
    for n in range(30)
)
OTHER = "Refunds are issued within 14 days. Shipping takes five business days."


def test_summary_request_uses_the_latest_upload(ingest, monkeypatch):
    # Small chunks so the paper spans many of them.
    from app.service.document_ingestion import DocumentIngestionService

    monkeypatch.setattr(DocumentIngestionService, "CHUNK_SIZE", 150)
    monkeypatch.setattr(DocumentIngestionService, "CHUNK_OVERLAP", 0)

    ingest("other.txt", OTHER)
    ingest("paper.txt", PAPER)

    orchestrator = Orchestrator()
    orchestrator.generator.llm_client = FakeLLM(
        ["Section 0 explains finding number 0 of the campus game study in detail."]
    )

    result = orchestrator.execute(
        "give me a summary of this paper", verification_mode="soft"
    )

    sources = result["retrieved_sources"]

    assert result["retrieval_strategy"] == PlannerAgent.DOCUMENT_OVERVIEW
    assert {source["source"] for source in sources} == {"paper.txt"}
    assert len(sources) == 8
    # Chunks come from across the document, in reading order.
    numbers = [source["chunk_number"] for source in sources]
    assert numbers == sorted(numbers) and numbers[0] == 0
    # No similarity search was done, so no retrieval score is claimed.
    assert "retrieval_score" in result["confidence_result"]["excluded_components"]
