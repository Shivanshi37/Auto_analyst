"""
orchestrator.py

Enterprise-grade multi-agent orchestrator.

Purpose:
--------
Central runtime controller for the
entire trustworthy AI pipeline.

Responsibilities:
-----------------
1. Coordinate all AI agents
2. Manage retries and recovery
3. Execute verification policies
4. Track observability metrics
5. Export execution traces
6. Persist execution history
7. Handle failures gracefully
8. Produce final AI decisions
9. Support enterprise monitoring

Architecture:
-------------
Planner
   ↓
Retriever
   ↓
Context Builder
   ↓
Generator
   ↓
Critic
   ↓
Quality Scorer
   ↓
Verifier
   ↓
Hallucination Detector
   ↓
Source Triangulator
   ↓
Verification Strategy
   ↓
Confidence Calculator
   ↓
Decision Maker
   ↓
Observability Layer
"""

import logging
import time
import traceback
import uuid
from typing import Dict,Any,List,Optional

from app.llm.llm_factory import LLMError

logger = logging.getLogger(__name__)

# =====================================
# Planner
# =====================================
from app.layer2_planner.planner import (
    PlannerAgent
)

# =====================================
# RAG
# =====================================
from app.layer3_rag.layer3a_retriever import (
    Retriever
)

from app.layer3_rag.layer3b_context_builder import (
    ContextBuilder
)

from app.layer3_rag.layer3c_generator import (
    Generator
)

# =====================================
# Critic
# =====================================
from app.layer4_critic.critic import (
    CriticAgent
)

from app.layer4_critic.quality_scorer import (
    QualityScorer
)

# =====================================
# Verification
# =====================================
from app.layer5_verification.verifier import (
    VerificationAgent
)

from app.layer5_verification.hallucination_detector import (
    HallucinationDetector
)

from app.layer5_verification.source_triangulator import (
    SourceTriangulator
)

from app.layer5_verification.verification_strategy import (
    VerificationStrategy
)

# =====================================
# Decision Layer
# =====================================
from app.layer7_decision.decision_maker import (
    DecisionMaker
)

from app.layer7_decision.confidence_calculator import (
    ConfidenceCalculator
)
from app.layer7_decision.no_answer import (
    build_no_answer,
    clear_answer_metrics
)

# =====================================
# Observability
# =====================================
from app.layer8_observability.logger import (
    PipelineLogger
)

from app.layer8_observability.metrics import (
    MetricsCollector
)

from app.layer8_observability.db_store import (
    DatabaseStore
)

from app.layer8_observability.trace_exporter import (
    TraceExporter
)


class Orchestrator:
    """
    Enterprise-grade AI orchestrator.
    """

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

    def __init__(
        self,
        provider: str = "groq"
    ):
        """
        Initialize pipeline services.
        """

        self.provider = provider

        self.retriever = Retriever()

        self.generator = Generator(
            provider=provider
        )

        self.db_store = DatabaseStore()

    # =====================================
    # Main Execution
    # =====================================
    def execute(
        self,
        query: str,
        verification_mode: str = "balanced",
        messages: Optional[List[dict]] = None
    ) -> Dict[str, Any]:
        """
        Execute full AI pipeline.
        """
    
        if messages is None:
            messages = []

        # =================================
        # Query ID
        # =================================
        query_id = str(uuid.uuid4())

        # =================================
        # Metrics
        # =================================
        metrics = MetricsCollector()

        metrics.start_timer()

        metrics.add_event(
            "pipeline_started",
            {
                "query": query,
                "provider": self.provider
            }
        )

        retry_count = 0

        execution_trace = []

        last_error = None

        # Conversation history as plain dicts (the gateway passes
        # pydantic models).
        history = [
            (
                message
                if isinstance(message, dict)
                else message.model_dump()
            )
            for message in messages
        ]

        # =================================
        # Retry Loop
        # =================================
        while retry_count <= self.MAX_RETRIES:

            # The trace describes the attempt that produced the
            # answer, so it starts empty on every attempt.
            execution_trace = []

            is_last_attempt = (
                retry_count >= self.MAX_RETRIES
            )

            top_k = self.TOP_K_SCHEDULE[
                min(
                    retry_count,
                    len(self.TOP_K_SCHEDULE) - 1
                )
            ]

            try:

                logger.info(
                    "Pipeline attempt %s | top_k=%s",
                    retry_count + 1,
                    top_k
                )

                # ==========================
                # STEP 1 → Planning
                # ==========================
                metrics.start_step(
                    "planning"
                )

                plan = (
                    PlannerAgent.generate_plan(
                        query
                    )
                )

                metrics.stop_step(
                    "planning"
                )

                execution_trace.append(
                    "planning_completed"
                )

                # ==========================
                # STEP 2 → Retrieval
                # ==========================
                metrics.start_step(
                    "retrieval"
                )

                # The plan decides how to retrieve: whole-document
                # questions get chunks sampled across one document,
                # everything else gets similarity search.
                overview = (
                    plan.get("retrieval_strategy")
                    == PlannerAgent.DOCUMENT_OVERVIEW
                )

                if overview:

                    # A summary needs more context than a single
                    # fact, so it starts wider.
                    top_k = min(
                        top_k + self.OVERVIEW_EXTRA_CHUNKS,
                        self.OVERVIEW_MAX_CHUNKS
                    )

                    retrieval_results = (
                        self.retriever.retrieve_overview(
                            query,
                            max_chunks=top_k
                        )
                    )

                else:

                    retrieval_results = self.retriever.retrieve(
                        query,
                        top_k=top_k
                    )

                metrics.stop_step("retrieval")

                retrieved_docs = [
                    item["document"]
                    for item in retrieval_results
                ]

                execution_trace.append(
                     "retrieval_completed"
                )
                

                retrieval_scores = [
                    item["score"]
                    for item in retrieval_results
                    if item.get("score") is not None
                ]

                average_retrieval_score = (
                    round(
                        sum(retrieval_scores)
                        / len(retrieval_scores),
                        4
                    )
                    if retrieval_scores
                    else None
                )

                # ==========================
                # Empty Retrieval
                # ==========================
                if not retrieved_docs:

                    # Nothing is indexed. Retrying cannot change
                    # that, so fail once with a clear message.
                    metrics.add_event(
                        "empty_retrieval"
                    )

                    last_error = (
                        "No documents are indexed. "
                        "Upload a document first."
                    )

                    break

                # ==========================
                # STEP 3 → Context Builder
                # ==========================
                metrics.start_step(
                    "context_builder"
                )

                context = (
                    ContextBuilder.build_context(
                        retrieval_results,
                        max_context_chars=(
                            self.CONTEXT_CHARS_PER_CHUNK
                            * top_k
                        )
                    )
                )

                metrics.stop_step(
                    "context_builder"
                )

                execution_trace.append(
                    "context_built"
                )

                # ==========================
                # STEP 4 → Generation
                # ==========================
                metrics.start_step(
                    "generation"
                )

                generated_response = (
                    self.generator.generate(
                        query=query,
                        context=context,
                        history=history
                    )
                )

                metrics.stop_step(
                    "generation"
                )

                execution_trace.append(
                    "generation_completed"
                )

                # ==========================
                # STEP 5 → Critic
                # ==========================
                metrics.start_step(
                    "critic"
                )

                critic_result = (
                    CriticAgent.evaluate(
                        query=query,
                        response=(
                            generated_response
                        )
                    )
                )

                metrics.stop_step(
                    "critic"
                )

                execution_trace.append(
                    "critic_completed"
                )

                # ==========================
                # STEP 6 → Quality
                # ==========================
                metrics.start_step(
                    "quality_scoring"
                )

                quality_result = (
                    QualityScorer.calculate_score(
                        critic_result=(
                            critic_result
                        ),
                        response=(
                            generated_response
                        ),
                        retrieved_docs_count=(
                            len(retrieved_docs)
                        ),
                        average_retrieval_score=(
                            average_retrieval_score
                            if average_retrieval_score
                            is not None
                            else 1.0
                        )
                    )
                )

                metrics.stop_step(
                    "quality_scoring"
                )

                execution_trace.append(
                    "quality_scored"
                )

                # ==========================
                # STEP 7 → Verification
                # ==========================
                metrics.start_step(
                    "verification"
                )

                verification_result = (
                    VerificationAgent.verify(
                        response=(
                            generated_response
                        ),
                        retrieved_context=(
                            context
                        ),
                        context_chunks=retrieved_docs
                    )
                )

                metrics.stop_step(
                    "verification"
                )

                execution_trace.append(
                    "verification_completed"
                )

                # ==========================
                # STEP 8 → Hallucination
                # ==========================
                metrics.start_step(
                    "hallucination_detection"
                )

                hallucination_result = (
                    HallucinationDetector.detect(
                        response=(
                            generated_response
                        ),

                        verified_claims=
                        verification_result.get(
                            "verified_claims",
                            []
                        ),

                        unverified_claims=
                        verification_result.get(
                            "unverified_claims",
                            []
                        ),

                        partially_verified_claims=
                        verification_result.get(
                            "partially_verified_claims",
                            []
                        )
                    )
                )

                metrics.stop_step(
                    "hallucination_detection"
                )

                execution_trace.append(
                    "hallucination_checked"
                )

                # ==========================
                # STEP 9 → Triangulation
                # ==========================
                metrics.start_step(
                    "triangulation"
                )

                # Each chunk carries the file it came from, so the
                # triangulator can tell real sources apart.
                triangulation_input = [
                    {
                        "text": item["document"],
                        "source": (
                            (item.get("metadata") or {})
                            .get("source", "unknown")
                        )
                    }
                    for item in retrieval_results
                ]

                triangulation_result = (
                    SourceTriangulator.triangulate(
                        triangulation_input
                    )
                )

                metrics.stop_step(
                    "triangulation"
                )

                execution_trace.append(
                    "triangulation_completed"
                )

                # ==========================
                # STEP 10 → Strategy
                # ==========================
                metrics.start_step(
                    "verification_strategy"
                )
                strategy_result = (
                    VerificationStrategy.evaluate(
                        verification_result=(
                            verification_result
                        ),
                        mode=verification_mode
                    )
                )

                metrics.stop_step(
                    "verification_strategy"
                )

                execution_trace.append(
                    "strategy_completed"
                )

                # ==========================
                # STEP 11 → Confidence
                # ==========================
                metrics.start_step(
                    "confidence_calculation"
                )

                confidence_result = (
                    ConfidenceCalculator.calculate(
                        quality_result=(
                            quality_result
                        ),

                        verification_result=(
                            verification_result
                        ),

                        hallucination_result=(
                            hallucination_result
                        ),

                        triangulation_result=(
                            triangulation_result
                        ),

                        strategy_result=(
                            strategy_result
                        ),

                        average_retrieval_score=(
                            average_retrieval_score
                        )
                    )
                )

                metrics.stop_step(
                    "confidence_calculation"
                )

                execution_trace.append(
                    "confidence_calculated"
                )

                # ==========================
                # Retry Decision
                # ==========================
                should_retry = (
                    strategy_result.get(
                        "retry_recommended",
                        False
                    )
                )

                critic_retry = (
                    critic_result.get(
                        "needs_more_research",
                        False
                    )
                )

                hallucination_high = (
                    hallucination_result.get(
                        "severity"
                    ) == "high"
                )
                # An honest "the documents do not cover this" is a
                # valid final answer; retrying it wastes LLM calls.
                insufficient_context = critic_result.get(
                    "insufficient_context",
                    False
                )

                wants_retry = (
                    should_retry
                    or critic_retry
                    or hallucination_high
                ) and not insufficient_context

                # On the last attempt the answer is returned anyway,
                # marked as not approved by the decision step,
                # instead of discarding it and returning nothing.
                if wants_retry and not is_last_attempt:

                    retry_count += 1

                    metrics.add_event(
                        "retry_triggered",
                        {
                            "retry_count": retry_count,
                            "strategy_retry": should_retry,
                            "critic_retry": critic_retry,
                            "hallucination_high": hallucination_high,
                            "hallucination_severity": hallucination_result.get("severity")
                        }
                    )

                    continue

                # ==========================
                # STEP 12 → Decision
                # ==========================
                metrics.start_step(
                    "decision_making"
                )

                final_decision = (
                    DecisionMaker.make_decision(
                        query=query,

                        generated_response=
                        generated_response,

                        quality_result=
                        quality_result,

                        verification_result=
                        verification_result,

                        hallucination_result=
                        hallucination_result,

                        strategy_result=
                        strategy_result,

                        triangulation_result=
                        triangulation_result,

                        confidence_result=
                        confidence_result
                    )
                )

                metrics.stop_step(
                    "decision_making"
                )

                # An honest "not in the documents" reply makes no
                # claims, so it is reported as no answer instead of
                # as an unsupported one.
                if insufficient_context:

                    final_decision, confidence_result = (
                        build_no_answer(
                            query=query,
                            generated_response=generated_response
                        )
                    )

                execution_trace.append(
                    "decision_completed"
                )

                # ==========================
                # Complete Metrics
                # ==========================
                metrics.stop_timer()

                metrics_result = (
                    metrics.generate_metrics(
                        retry_count=(
                            retry_count
                        ),

                        final_status="success",

                        verification_score=
                        verification_result.get(
                            "verification_score",
                            0.0
                        ),

                        confidence_score=(
                            confidence_result.get(
                                "confidence_score"
                            )
                            or 0.0
                        ),

                        hallucination_risk=
                        hallucination_result.get(
                            "severity",
                            "low"
                        ),

                        token_count=len(
                            generated_response.split()
                        )
                    )
                )

                if insufficient_context:

                    metrics_result = clear_answer_metrics(
                        metrics_result
                    )

                # Retrieved chunks with their source and similarity,
                # so the caller can see what the answer was based on.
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
                    for item in retrieval_results
                ]

                # ==========================
                # Final Trace
                # ==========================
                execution_payload = {

                    "query_id": query_id,

                    "provider":
                        self.provider,

                    "query": query,

                    "plan": plan,

                    "retrieved_documents":
                        retrieved_docs,

                    "retrieved_sources":
                        retrieved_sources,

                    "top_k": top_k,

                    "retrieval_strategy":
                        plan.get("retrieval_strategy"),

                    "generated_response":
                        generated_response,

                    "critic_result":
                        critic_result,

                    "quality_result":
                        quality_result,

                    "verification_result":
                        verification_result,

                    "hallucination_result":
                        hallucination_result,

                    "triangulation_result":
                        triangulation_result,

                    "strategy_result":
                        strategy_result,

                    "confidence_result":
                        confidence_result,

                    "metrics_result":
                        metrics_result,

                    "final_decision":
                        final_decision,

                    "execution_trace":
                        execution_trace
                }

                # ==========================
                # Structured Logging
                # ==========================
                PipelineLogger.log_execution(
                    query_id=query_id,
                    log_data=(
                        execution_payload
                    )
                )

                # ==========================
                # Database Storage
                # ==========================
                self.db_store.save_execution(
                    query_id=query_id,

                    query=query,

                    generated_response=
                    generated_response,

                    metrics=metrics_result,

                    provider=self.provider
                )

                # ==========================
                # Metrics Storage
                # ==========================
                self.db_store.save_metrics(
                    query_id=query_id,
                    metrics=metrics_result
                )

                # ==========================
                # Trace Export
                # ==========================
                TraceExporter.export_trace(
                    query_id=query_id,
                    trace_data=(
                        execution_payload
                    )
                )

                # ==========================
                # Success Event
                # ==========================
                metrics.add_event(
                    "pipeline_completed"
                )

                # ==========================
                # Final Response
                # ==========================
                return {
                    "status": "success",

                    "query_id": query_id,

                    "final_decision":
                        final_decision,

                    "confidence_result":
                        confidence_result,

                    "metrics_result":
                        metrics_result,

                    "retrieved_sources":
                        retrieved_sources,

                    "retrieval_strategy":
                        plan.get("retrieval_strategy"),

                    "execution_trace":
                        execution_trace
                }

            # ==============================
            # LLM Provider Failure
            # ==============================
            except LLMError as error:

                # The LLM client already retried with backoff.
                # Running the whole pipeline again would only
                # multiply the provider calls.
                last_error = str(error)

                metrics.add_event(
                    "llm_error",
                    {"error": str(error)}
                )

                PipelineLogger.log_error(
                    query_id=query_id,
                    error=error,
                    context={"query": query}
                )

                break

            # ==============================
            # Error Handling
            # ==============================
            except Exception as error:

                retry_count += 1

                last_error = str(error)

                metrics.add_event(
                    "pipeline_error",
                    {
                        "error": str(error)
                    }
                )

                PipelineLogger.log_error(
                    query_id=query_id,
                    error=error,
                    context={
                        "query": query,
                        "retry_count":
                            retry_count
                    }
                )

                self.db_store.save_error(
                    query_id=query_id,

                    error_type=
                    type(error).__name__,

                    error_message=
                    str(error),

                    traceback_data=
                    traceback.format_exc()
                )

                logger.error(
                    "Pipeline error: %s",
                    error
                )

        # =================================
        # Failure Response
        # =================================
        metrics.stop_timer()

        failed_metrics = (
            metrics.generate_metrics(
                retry_count=retry_count,

                final_status="failed",

                verification_score=0.0,

                confidence_score=0.0,

                hallucination_risk="high"
            )
        )

        return {
            "status": "failed",

            "query_id": query_id,

            "message": (
                last_error
                or "Pipeline failed after maximum retries."
            ),

            "retry_count":
                retry_count,

            "last_error":
                last_error,

            "metrics_result":
                failed_metrics
        }