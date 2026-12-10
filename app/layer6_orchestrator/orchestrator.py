"""
orchestrator.py

The pipeline expressed as a LangGraph state graph.

The control flow is declared as nodes and edges:

    START
      -> plan
      -> retrieve --(nothing indexed)--------------------> END
      |           --(no chunk is about the question)-----> no_answer -> END
      -> generate --(LLM provider failed)----------------> END
      -> critique --(answer is "not in the documents")--> no_answer -> END
      -> verify
      -> assess --(retry wanted, attempts left)--> widen_search
      |                                               |
      |             retrieve <------------------------+
      -> decide
      -> END

State
-----
Every node receives the shared state and returns only the fields it
changed. LangGraph merges them and picks the next node.

Per-request objects that are not part of the answer (the metrics
collector) travel in the run config, not in the state.
"""

import logging
import traceback
import uuid
from contextlib import contextmanager
from typing import Any, Dict, List, Optional, TypedDict

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph

from app.llm.llm_factory import LLMError

from app.layer2_planner.planner import PlannerAgent

from app.layer3_rag.layer3a_retriever import Retriever
from app.layer3_rag.vector_store import ChromaVectorStore
from app.layer3_rag.layer3b_context_builder import ContextBuilder
from app.layer3_rag.layer3c_generator import Generator

from app.layer4_critic.critic import CriticAgent
from app.layer4_critic.quality_scorer import QualityScorer

from app.layer5_verification.verifier import VerificationAgent
from app.layer5_verification.hallucination_detector import (
    HallucinationDetector
)
from app.layer5_verification.source_triangulator import (
    SourceTriangulator
)
from app.layer5_verification.verification_strategy import (
    VerificationStrategy
)

from app.layer7_decision.decision_maker import DecisionMaker
from app.layer7_decision.confidence_calculator import (
    ConfidenceCalculator
)
from app.layer7_decision.no_answer import (
    build_no_answer,
    clear_answer_metrics
)

from app.layer8_observability.logger import PipelineLogger
from app.layer8_observability.metrics import MetricsCollector
from app.layer8_observability.db_store import DatabaseStore
from app.layer8_observability.trace_exporter import TraceExporter

logger = logging.getLogger(__name__)


class PipelineState(TypedDict, total=False):
    """Everything the pipeline knows about one request."""

    # Input
    query: str
    verification_mode: str
    history: List[dict]

    # Retry bookkeeping
    retry_count: int
    top_k: int

    # Step outputs
    plan: Dict[str, Any]
    retrieval_results: List[dict]
    average_retrieval_score: Optional[float]
    context: str
    generated_response: str
    critic_result: Dict[str, Any]
    quality_result: Dict[str, Any]
    verification_result: Dict[str, Any]
    hallucination_result: Dict[str, Any]
    triangulation_result: Dict[str, Any]
    strategy_result: Dict[str, Any]
    confidence_result: Dict[str, Any]
    final_decision: Dict[str, Any]

    # Set by `assess`, read by the routing function after it.
    wants_retry: bool

    # Set by `retrieve` when documents exist but none is about the
    # question.
    nothing_relevant: bool

    # Steps completed in the attempt that produced the answer.
    execution_trace: List[str]

    # Set when the run cannot produce an answer.
    error: Optional[str]


@contextmanager
def _timed(config: RunnableConfig, step_name: str):
    """Record how long a step takes in this request's metrics."""

    metrics = config["configurable"]["metrics"]

    metrics.start_step(step_name)

    try:
        yield
    finally:
        metrics.stop_step(step_name)


class Orchestrator:
    """LangGraph implementation of the Auto-Analyst pipeline."""

    MAX_RETRIES = 3

    # Chunks retrieved on each attempt. A retry widens the search
    # so the model sees more context than it did the first time;
    # re-running with identical inputs would only repeat the answer.
    TOP_K_SCHEDULE = [3, 5, 7, 9]

    # Whole-document questions retrieve this many more chunks,
    # up to a cap that still fits the generator's context limit.
    OVERVIEW_EXTRA_CHUNKS = 5
    OVERVIEW_MAX_CHUNKS = 9

    # Characters of context allowed per retrieved chunk.
    CONTEXT_CHARS_PER_CHUNK = 1300

    # LangGraph stops a run after this many node executions. The
    # longest path (four attempts) is 25, so leave headroom.
    RECURSION_LIMIT = 50

    def __init__(self, provider: str = "groq"):

        self.provider = provider

        self.retriever = Retriever()

        self.generator = Generator(provider=provider)

        self.db_store = DatabaseStore()

        # Used to tell an empty index from an off-topic question.
        self.vector_store = ChromaVectorStore()

        self.graph = self._build_graph()

    # =====================================
    # Graph definition
    # =====================================
    def _build_graph(self):

        graph = StateGraph(PipelineState)

        graph.add_node("plan", self._plan)
        graph.add_node("retrieve", self._retrieve)
        graph.add_node("generate", self._generate)
        graph.add_node("critique", self._critique)
        graph.add_node("verify", self._verify)
        graph.add_node("assess", self._assess)
        graph.add_node("widen_search", self._widen_search)
        graph.add_node("decide", self._decide)
        graph.add_node("no_answer", self._no_answer)

        graph.add_edge(START, "plan")
        graph.add_edge("plan", "retrieve")

        graph.add_conditional_edges(
            "retrieve",
            self._after_retrieve,
            {
                "generate": "generate",
                "no_answer": "no_answer",
                "stop": END
            }
        )

        graph.add_conditional_edges(
            "generate",
            self._after_generate,
            {"critique": "critique", "stop": END}
        )

        graph.add_conditional_edges(
            "critique",
            self._after_critique,
            {"verify": "verify", "no_answer": "no_answer"}
        )

        graph.add_edge("no_answer", END)

        graph.add_edge("verify", "assess")

        graph.add_conditional_edges(
            "assess",
            self._after_assess,
            {"retry": "widen_search", "decide": "decide"}
        )

        # The loop: a retry goes back to retrieval.
        graph.add_edge("widen_search", "retrieve")

        graph.add_edge("decide", END)

        return graph.compile()

    # =====================================
    # Nodes
    # =====================================
    def _plan(
        self,
        state: PipelineState,
        config: RunnableConfig
    ) -> dict:
        """Choose how to retrieve for this question."""

        with _timed(config, "planning"):

            plan = PlannerAgent.generate_plan(state["query"])

        return {
            "plan": plan,
            "execution_trace": ["planning_completed"]
        }

    def _retrieve(
        self,
        state: PipelineState,
        config: RunnableConfig
    ) -> dict:
        """Fetch chunks and build the context for the generator."""

        query = state["query"]

        top_k = self.TOP_K_SCHEDULE[
            min(
                state["retry_count"],
                len(self.TOP_K_SCHEDULE) - 1
            )
        ]

        logger.info(
            "Pipeline attempt %s | top_k=%s",
            state["retry_count"] + 1,
            top_k
        )

        with _timed(config, "retrieval"):

            # The plan decides how to retrieve: whole-document
            # questions get chunks sampled across one document,
            # everything else gets similarity search.
            if (
                state["plan"].get("retrieval_strategy")
                == PlannerAgent.DOCUMENT_OVERVIEW
            ):

                # A summary needs more context than a single fact,
                # so it starts wider.
                top_k = min(
                    top_k + self.OVERVIEW_EXTRA_CHUNKS,
                    self.OVERVIEW_MAX_CHUNKS
                )

                results = self.retriever.retrieve_overview(
                    query,
                    max_chunks=top_k
                )

            else:

                results = self.retriever.retrieve(
                    query,
                    top_k=top_k
                )

        if not results:

            config["configurable"]["metrics"].add_event(
                "empty_retrieval"
            )

            if not self.vector_store.chunk_ids():

                # Nothing is indexed. Retrying cannot change that.
                return {
                    "retrieval_results": [],
                    "error": (
                        "No documents are indexed. "
                        "Upload a document first."
                    )
                }

            # Documents exist but none is about the question. That
            # is a "not in the documents" answer, and it needs no
            # LLM call to say so.
            return {
                "top_k": top_k,
                "retrieval_results": [],
                "nothing_relevant": True,
                "generated_response": (
                    Generator.INSUFFICIENT_CONTEXT_MESSAGE
                ),
                "execution_trace": state["execution_trace"] + [
                    "retrieval_completed"
                ]
            }

        scores = [
            item["score"]
            for item in results
            if item.get("score") is not None
        ]

        with _timed(config, "context_builder"):

            context = ContextBuilder.build_context(
                results,
                max_context_chars=(
                    self.CONTEXT_CHARS_PER_CHUNK * top_k
                )
            )

        return {
            "top_k": top_k,
            "retrieval_results": results,
            "average_retrieval_score": (
                round(sum(scores) / len(scores), 4)
                if scores
                else None
            ),
            "context": context,
            "execution_trace": state["execution_trace"] + [
                "retrieval_completed",
                "context_built"
            ]
        }

    def _generate(
        self,
        state: PipelineState,
        config: RunnableConfig
    ) -> dict:
        """Write the answer from the retrieved context."""

        try:

            with _timed(config, "generation"):

                response = self.generator.generate(
                    query=state["query"],
                    context=state["context"],
                    history=state["history"]
                )

        except LLMError as error:

            # The LLM client already retried with backoff. Running
            # the pipeline again would only multiply provider calls.
            config["configurable"]["metrics"].add_event(
                "llm_error",
                {"error": str(error)}
            )

            PipelineLogger.log_error(
                query_id=config["configurable"]["query_id"],
                error=error,
                context={"query": state["query"]}
            )

            return {"error": str(error)}

        return {
            "generated_response": response,
            "execution_trace": state["execution_trace"] + [
                "generation_completed"
            ]
        }

    def _critique(
        self,
        state: PipelineState,
        config: RunnableConfig
    ) -> dict:
        """Rule-based critique and quality score."""

        response = state["generated_response"]

        with _timed(config, "critic"):

            critic_result = CriticAgent.evaluate(
                query=state["query"],
                response=response
            )

        average_score = state["average_retrieval_score"]

        with _timed(config, "quality_scoring"):

            quality_result = QualityScorer.calculate_score(
                critic_result=critic_result,
                response=response,
                retrieved_docs_count=len(
                    state["retrieval_results"]
                ),
                average_retrieval_score=(
                    average_score
                    if average_score is not None
                    else 1.0
                )
            )

        return {
            "critic_result": critic_result,
            "quality_result": quality_result,
            "execution_trace": state["execution_trace"] + [
                "critic_completed",
                "quality_scored"
            ]
        }

    def _verify(
        self,
        state: PipelineState,
        config: RunnableConfig
    ) -> dict:
        """Check each sentence of the answer against the sources."""

        response = state["generated_response"]

        results = state["retrieval_results"]

        with _timed(config, "verification"):

            verification_result = VerificationAgent.verify(
                response=response,
                retrieved_context=state["context"],
                context_chunks=[
                    item["document"] for item in results
                ]
            )

        with _timed(config, "hallucination_detection"):

            hallucination_result = HallucinationDetector.detect(
                response=response,
                verified_claims=verification_result.get(
                    "verified_claims", []
                ),
                unverified_claims=verification_result.get(
                    "unverified_claims", []
                ),
                partially_verified_claims=verification_result.get(
                    "partially_verified_claims", []
                )
            )

        with _timed(config, "triangulation"):

            # Each chunk carries the file it came from, so the
            # triangulator can tell real sources apart.
            triangulation_result = SourceTriangulator.triangulate(
                [
                    {
                        "text": item["document"],
                        "source": (
                            (item.get("metadata") or {})
                            .get("source", "unknown")
                        )
                    }
                    for item in results
                ]
            )

        return {
            "verification_result": verification_result,
            "hallucination_result": hallucination_result,
            "triangulation_result": triangulation_result,
            "execution_trace": state["execution_trace"] + [
                "verification_completed",
                "hallucination_checked",
                "triangulation_completed"
            ]
        }

    def _assess(
        self,
        state: PipelineState,
        config: RunnableConfig
    ) -> dict:
        """Apply the verification mode and decide whether to retry."""

        critic_result = state["critic_result"]

        hallucination_result = state["hallucination_result"]

        with _timed(config, "verification_strategy"):

            strategy_result = VerificationStrategy.evaluate(
                verification_result=state["verification_result"],
                mode=state["verification_mode"]
            )

        with _timed(config, "confidence_calculation"):

            confidence_result = ConfidenceCalculator.calculate(
                quality_result=state["quality_result"],
                verification_result=state["verification_result"],
                hallucination_result=hallucination_result,
                triangulation_result=state["triangulation_result"],
                strategy_result=strategy_result,
                average_retrieval_score=(
                    state["average_retrieval_score"]
                )
            )

        strategy_retry = strategy_result.get(
            "retry_recommended", False
        )

        critic_retry = critic_result.get(
            "needs_more_research", False
        )

        hallucination_high = (
            hallucination_result.get("severity") == "high"
        )

        # An honest "the documents do not cover this" is a valid
        # final answer; retrying it wastes LLM calls.
        insufficient_context = critic_result.get(
            "insufficient_context", False
        )

        wants_retry = (
            strategy_retry
            or critic_retry
            or hallucination_high
        ) and not insufficient_context

        if wants_retry and state["retry_count"] < self.MAX_RETRIES:

            config["configurable"]["metrics"].add_event(
                "retry_triggered",
                {
                    "retry_count": state["retry_count"] + 1,
                    "strategy_retry": strategy_retry,
                    "critic_retry": critic_retry,
                    "hallucination_high": hallucination_high,
                    "hallucination_severity": (
                        hallucination_result.get("severity")
                    )
                }
            )

        return {
            "strategy_result": strategy_result,
            "confidence_result": confidence_result,
            "wants_retry": wants_retry,
            "execution_trace": state["execution_trace"] + [
                "strategy_completed",
                "confidence_calculated"
            ]
        }

    def _widen_search(self, state: PipelineState) -> dict:
        """Start another attempt with a wider retrieval."""

        return {
            "retry_count": state["retry_count"] + 1,
            # The trace describes the attempt that produced the
            # answer, so it starts again (planning is not repeated).
            "execution_trace": ["planning_completed"]
        }

    def _decide(
        self,
        state: PipelineState,
        config: RunnableConfig
    ) -> dict:
        """Approve or reject the answer."""

        with _timed(config, "decision_making"):

            final_decision = DecisionMaker.make_decision(
                query=state["query"],
                generated_response=state["generated_response"],
                quality_result=state["quality_result"],
                verification_result=state["verification_result"],
                hallucination_result=state["hallucination_result"],
                strategy_result=state["strategy_result"],
                triangulation_result=state["triangulation_result"],
                confidence_result=state["confidence_result"]
            )

        return {
            "final_decision": final_decision,
            "execution_trace": state["execution_trace"] + [
                "decision_completed"
            ]
        }

    def _no_answer(self, state: PipelineState) -> dict:
        """
        Report an honest "not in the documents" reply.

        The reply makes no claims, so verification is skipped
        instead of scoring it as an unsupported answer.
        """

        final_decision, confidence_result = build_no_answer(
            query=state["query"],
            generated_response=state["generated_response"]
        )

        return {
            "final_decision": final_decision,
            "confidence_result": confidence_result,
            "execution_trace": state["execution_trace"] + [
                "no_answer_returned"
            ]
        }

    # =====================================
    # Routing (conditional edges)
    # =====================================
    @staticmethod
    def _after_retrieve(state: PipelineState) -> str:

        if state.get("error"):
            return "stop"

        if state.get("nothing_relevant"):
            return "no_answer"

        return "generate"

    @staticmethod
    def _after_generate(state: PipelineState) -> str:

        return "stop" if state.get("error") else "critique"

    @staticmethod
    def _after_critique(state: PipelineState) -> str:

        if state["critic_result"].get("insufficient_context"):
            return "no_answer"

        return "verify"

    def _after_assess(self, state: PipelineState) -> str:

        # On the last attempt the answer is returned anyway, marked
        # as not approved by the decision step, instead of being
        # discarded.
        if (
            state["wants_retry"]
            and state["retry_count"] < self.MAX_RETRIES
        ):
            return "retry"

        return "decide"

    # =====================================
    # Main Execution
    # =====================================
    def execute(
        self,
        query: str,
        verification_mode: str = "balanced",
        messages: Optional[List[dict]] = None
    ) -> Dict[str, Any]:
        """Run the graph for one question."""

        query_id = str(uuid.uuid4())

        metrics = MetricsCollector()

        metrics.start_timer()

        metrics.add_event(
            "pipeline_started",
            {"query": query, "provider": self.provider}
        )

        initial_state: PipelineState = {
            "query": query,
            "verification_mode": verification_mode,
            # Conversation history as plain dicts (the gateway
            # passes pydantic models).
            "history": [
                (
                    message
                    if isinstance(message, dict)
                    else message.model_dump()
                )
                for message in (messages or [])
            ],
            "retry_count": 0,
            "execution_trace": [],
            "error": None
        }

        try:

            state = self.graph.invoke(
                initial_state,
                config={
                    "recursion_limit": self.RECURSION_LIMIT,
                    "configurable": {
                        "metrics": metrics,
                        "query_id": query_id
                    }
                }
            )

        except Exception as error:

            # A bug or an infrastructure failure inside a node.
            metrics.add_event(
                "pipeline_error",
                {"error": str(error)}
            )

            PipelineLogger.log_error(
                query_id=query_id,
                error=error,
                context={"query": query}
            )

            self.db_store.save_error(
                query_id=query_id,
                error_type=type(error).__name__,
                error_message=str(error),
                traceback_data=traceback.format_exc()
            )

            logger.error("Pipeline error: %s", error)

            return self._failure(
                query_id, metrics, 0, str(error)
            )

        if state.get("error"):

            return self._failure(
                query_id,
                metrics,
                state["retry_count"],
                state["error"]
            )

        return self._success(query_id, metrics, state)

    # =====================================
    # Responses
    # =====================================
    def _success(
        self,
        query_id: str,
        metrics: MetricsCollector,
        state: PipelineState
    ) -> Dict[str, Any]:

        metrics.stop_timer()

        response = state["generated_response"]

        results = state["retrieval_results"]

        plan = state["plan"]

        answered = state["final_decision"].get("answered", True)

        metrics_result = metrics.generate_metrics(
            retry_count=state["retry_count"],
            final_status="success",
            verification_score=state.get(
                "verification_result", {}
            ).get("verification_score", 0.0),
            confidence_score=(
                state["confidence_result"].get("confidence_score")
                or 0.0
            ),
            hallucination_risk=state.get(
                "hallucination_result", {}
            ).get("severity", "low"),
            token_count=len(response.split())
        )

        if not answered:

            metrics_result = clear_answer_metrics(metrics_result)

        # Retrieved chunks with their source and similarity, so
        # the caller can see what the answer was based on.
        retrieved_sources = [
            {
                "source": (
                    (item.get("metadata") or {})
                    .get("source", "unknown")
                ),
                "chunk_number": (
                    (item.get("metadata") or {})
                    .get("chunk_number")
                ),
                "score": item.get("score"),
                "text": item["document"]
            }
            for item in results
        ]

        execution_payload = {
            "query_id": query_id,
            "provider": self.provider,
            "query": state["query"],
            "plan": plan,
            "retrieved_documents": [
                item["document"] for item in results
            ],
            "retrieved_sources": retrieved_sources,
            "top_k": state["top_k"],
            "retrieval_strategy": plan.get("retrieval_strategy"),
            "generated_response": response,
            "critic_result": state.get("critic_result"),
            "quality_result": state.get("quality_result"),
            "verification_result": state.get("verification_result"),
            "hallucination_result": state.get("hallucination_result"),
            "triangulation_result": state.get("triangulation_result"),
            "strategy_result": state.get("strategy_result"),
            "confidence_result": state["confidence_result"],
            "metrics_result": metrics_result,
            "final_decision": state["final_decision"],
            "execution_trace": state["execution_trace"]
        }

        PipelineLogger.log_execution(
            query_id=query_id,
            log_data=execution_payload
        )

        self.db_store.save_execution(
            query_id=query_id,
            query=state["query"],
            generated_response=response,
            metrics=metrics_result,
            provider=self.provider
        )

        self.db_store.save_metrics(
            query_id=query_id,
            metrics=metrics_result
        )

        TraceExporter.export_trace(
            query_id=query_id,
            trace_data=execution_payload
        )

        metrics.add_event("pipeline_completed")

        return {
            "status": "success",
            "query_id": query_id,
            "final_decision": state["final_decision"],
            "confidence_result": state["confidence_result"],
            "metrics_result": metrics_result,
            "retrieved_sources": retrieved_sources,
            "retrieval_strategy": plan.get("retrieval_strategy"),
            "execution_trace": state["execution_trace"]
        }

    @staticmethod
    def _failure(
        query_id: str,
        metrics: MetricsCollector,
        retry_count: int,
        message: str
    ) -> Dict[str, Any]:

        metrics.stop_timer()

        return {
            "status": "failed",
            "query_id": query_id,
            "message": (
                message
                or "Pipeline failed after maximum retries."
            ),
            "retry_count": retry_count,
            "last_error": message,
            "metrics_result": metrics.generate_metrics(
                retry_count=retry_count,
                final_status="failed",
                verification_score=0.0,
                confidence_score=0.0,
                hallucination_risk="high"
            )
        }
