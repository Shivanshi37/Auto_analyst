"""
Per-request timing and run metrics.

Times the whole request and each pipeline step. A step that runs more
than once (a retry) has its time added up, so step timings account for
the whole request. Also records events and derives throughput, a
reliability score and a health label for the run.
"""

import time
from datetime import datetime
from typing import Dict, Any


class MetricsCollector:
    """Collects timings and events for one request."""

    def __init__(self):
        """Initialize metrics state."""

        self.start_time = None

        self.end_time = None

        self.step_timings = {}

        self.pipeline_events = []

    def start_timer(self):
        """Start pipeline timer."""

        self.start_time = time.time()

    def stop_timer(self):
        """Stop pipeline timer."""

        self.end_time = time.time()

    def start_step(
        self,
        step_name: str
    ):
        """
        Start timing a pipeline step.

        A step can run more than once (a retry repeats retrieval,
        generation and verification). Its time is added up across
        runs, so the step timings account for the whole request and
        not only the last attempt.
        """

        entry = self.step_timings.setdefault(
            step_name,
            {"duration_seconds": 0.0, "runs": 0}
        )

        entry["start"] = time.time()

    def stop_step(
        self,
        step_name: str
    ):
        """Stop timing a pipeline step."""

        entry = self.step_timings.get(step_name)

        if entry is None or "start" not in entry:
            return

        entry["end"] = time.time()

        entry["runs"] += 1

        entry["duration_seconds"] = round(
            entry["duration_seconds"]
            + entry["end"] - entry["start"],
            3
        )

    def add_event(
        self,
        event_name: str,
        metadata: Dict[str, Any] = None
    ):
        """Record pipeline event."""

        self.pipeline_events.append({
            "event": event_name,
            "timestamp":
                datetime.now()
                .isoformat(),
            "metadata":
                metadata or {}
        })

    def get_execution_time(
        self
    ) -> float:
        """Calculate total pipeline time."""

        if (
            self.start_time is None
            or self.end_time is None
        ):
            return 0.0

        execution_time = (
            self.end_time
            - self.start_time
        )

        return round(
            execution_time,
            3
        )

    @staticmethod
    def calculate_throughput(
        token_count: int,
        execution_time: float
    ) -> float:
        """Estimate tokens/sec."""

        if execution_time <= 0:
            return 0.0

        return round(
            token_count
            / execution_time,
            2
        )

    @staticmethod
    def calculate_reliability(
        retry_count: int,
        hallucination_risk: str,
        verification_score: float
    ) -> float:
        """Calculate pipeline reliability."""

        retry_penalty = min(
            retry_count * 0.1,
            0.5
        )

        hallucination_penalty = {
            "low": 0.0,
            "medium": 0.2,
            "high": 0.5
        }.get(
            hallucination_risk,
            0.5
        )

        reliability = (
            verification_score
            - retry_penalty
            - hallucination_penalty
        )

        reliability = max(
            0.0,
            min(reliability, 1.0)
        )

        return round(
            reliability,
            2
        )

    @staticmethod
    def estimate_resource_usage(
        execution_time: float,
        retry_count: int
    ) -> str:
        """Estimate resource usage level."""

        score = (
            execution_time
            +
            (retry_count * 2)
        )

        if score < 5:
            return "low"

        elif score < 15:
            return "medium"

        return "high"

    def generate_metrics(
        self,
        retry_count: int,
        final_status: str,
        verification_score: float,
        confidence_score: float,
        hallucination_risk: str = "low",
        token_count: int = 0
    ) -> Dict[str, Any]:
        """
        Generate the run metrics payload.

        `final_status` is "success" or "failed"; `hallucination_risk`
        is "low", "medium" or "high"; `token_count` is an estimate.
        """

        execution_time = (
            self.get_execution_time()
        )

        throughput = (
            self.calculate_throughput(
                token_count,
                execution_time
            )
        )

        reliability_score = (
            self.calculate_reliability(
                retry_count=retry_count,
                hallucination_risk=(
                    hallucination_risk
                ),
                verification_score=(
                    verification_score
                )
            )
        )

        resource_usage = (
            self.estimate_resource_usage(
                execution_time=(
                    execution_time
                ),
                retry_count=retry_count
            )
        )

        success = (
            final_status == "success"
        )

        if (
            success
            and confidence_score >= 0.8
            and hallucination_risk == "low"
        ):
            pipeline_health = "healthy"

        elif success:
            pipeline_health = (
                "warning"
            )

        else:
            pipeline_health = (
                "critical"
            )

        return {
            "timestamp":
                datetime.now()
                .isoformat(),
            "pipeline_health":
                pipeline_health,
            "execution_time_seconds":
                execution_time,
            "retry_count":
                retry_count,
            "pipeline_success":
                success,
            "final_status":
                final_status,
            "verification_score":
                verification_score,
            "confidence_score":
                confidence_score,
            "hallucination_risk":
                hallucination_risk,
            "reliability_score":
                reliability_score,
            "throughput_tokens_per_second":
                throughput,
            "resource_usage":
                resource_usage,
            "step_timings":
                self.step_timings,
            "pipeline_events":
                self.pipeline_events
        }
