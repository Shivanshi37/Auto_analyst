"""
retry_loop.py

Enterprise-grade retry orchestration engine.

Purpose:
--------
Handles intelligent retry management
for the multi-agent AI pipeline.

Responsibilities:
-----------------
1. Centralize retry decisions
2. Prevent infinite retry loops
3. Apply adaptive retry policies
4. Track retry history
5. Support failure recovery
6. Enable risk-aware retries
7. Support exponential backoff
8. Enable retry observability

Why This Matters:
-----------------
Retries should NEVER be scattered
across orchestrator logic.

Centralized retry orchestration enables:

- cleaner architecture
- reusable retry policies
- adaptive recovery
- resilience engineering
- failure observability
- enterprise workflow control

Architecture:
-------------
Orchestrator
      ↓
Retry Manager
      ↓
Retry Policies
      ↓
Recovery Decisions
"""

import time
from datetime import datetime
from typing import Dict, Any


class RetryManager:
    """
    Enterprise retry controller.
    """

    # =====================================
    # Retry Configuration
    # =====================================
    MAX_RETRIES = 3

    BASE_BACKOFF_SECONDS = 1

    MAX_BACKOFF_SECONDS = 10

    # =====================================
    # Retryable Errors
    # =====================================
    RETRYABLE_ERRORS = [

        "TimeoutError",

        "ConnectionError",

        "RateLimitError",

        "TemporaryFailure",

        "VerificationFailure"
    ]

    # =====================================
    # Main Retry Decision
    # =====================================
    @classmethod
    def should_retry(
        cls,
        retry_count: int,
        critic_result: Dict[str, Any],
        strategy_result: Dict[str, Any],
        hallucination_result: Dict[str, Any] = None,
        error: Exception = None
    ) -> Dict[str, Any]:
        """
        Determine whether retry is needed.

        Args:
            retry_count:
                Current retry attempt

            critic_result:
                Critic evaluation result

            strategy_result:
                Verification strategy result

            hallucination_result:
                Hallucination analysis

            error:
                Optional runtime exception

        Returns:
            Retry decision payload
        """

        # =================================
        # Retry Limit
        # =================================
        if retry_count >= cls.MAX_RETRIES:

            return cls._build_response(
                retry=False,

                reason=
                "Maximum retries exceeded.",

                action="abort_pipeline",

                retry_count=retry_count
            )

        # =================================
        # Exception Retry
        # =================================
        if error is not None:

            error_name = (
                type(error).__name__
            )

            if (
                error_name
                in cls.RETRYABLE_ERRORS
            ):

                return cls._build_response(
                    retry=True,

                    reason=
                    f"Retryable error: "
                    f"{error_name}",

                    action=
                    "retry_pipeline",

                    retry_count=
                    retry_count,

                    backoff_seconds=
                    cls.calculate_backoff(
                        retry_count
                    )
                )

            return cls._build_response(
                retry=False,

                reason=
                f"Non-retryable error: "
                f"{error_name}",

                action=
                "abort_pipeline",

                retry_count=
                retry_count
            )