"""
state_manager.py

Enterprise-grade pipeline state manager.

Purpose:
--------
Tracks execution state for the
entire multi-agent AI runtime.

Responsibilities:
-----------------
1. Store pipeline state
2. Track completed steps
3. Track failures/retries
4. Maintain execution history
5. Support resumable workflows
6. Enable observability
7. Track state transitions
8. Maintain execution checkpoints
9. Support recovery mechanisms
10. Provide workflow introspection

Why This Matters:
-----------------
Complex AI systems require:

- execution tracking
- retry awareness
- workflow visibility
- failure recovery
- resumable execution
- auditability
- observability

Without state management:
    impossible workflow debugging

With state management:
    complete runtime awareness

Architecture:
-------------
Orchestrator
      ↓
State Manager
      ↓
Execution Tracking
      ↓
Recovery + Observability
"""

from copy import deepcopy
from datetime import datetime
from typing import Dict, List, Any


class PipelineStateManager:
    """
    Enterprise workflow state manager.
    """

    # =====================================
    # Valid Pipeline States
    # =====================================
    VALID_PIPELINE_STATES = [

        "initialized",

        "running",

        "retrying",

        "paused",

        "success",

        "failed",

        "cancelled"
    ]

    # =====================================
    # Initialization
    # =====================================
    def __init__(
        self,
        query_id: str
    ):
        """
        Initialize pipeline state.
        """

        self.state = {

            # ==============================
            # Metadata
            # ==============================
            "query_id":
                query_id,

            "created_at":
                datetime.now()
                .isoformat(),

            "updated_at":
                datetime.now()
                .isoformat(),

            # ==============================
            # Runtime State
            # ==============================
            "pipeline_status":
                "initialized",

            "current_step":
                None,

            "current_phase":
                None,

            # ==============================
            # Workflow Tracking
            # ==============================
            "completed_steps":
                [],

            "failed_steps":
                [],

            "skipped_steps":
                [],

            "retry_history":
                [],

            "execution_history":
                [],

            # ==============================
            # Retry Tracking
            # ==============================
            "retry_count":
                0,

            "max_retries":
                0,

            # ==============================
            # Outputs
            # ==============================
            "step_outputs":
                {},

            # ==============================
            # Metrics
            # ==============================
            "step_timings":
                {},

            # ==============================
            # Errors
            # ==============================
            "last_error":
                None,

            "error_history":
                [],

            # ==============================
            # Checkpoints
            # ==============================
            "checkpoints":
                []
        }

    # =====================================
    # Internal State Update
    # =====================================
    def _touch(self):
        """
        Update timestamp.
        """

        self.state[
            "updated_at"
        ] = datetime.now().isoformat()

    # =====================================
    # Pipeline Status
    # =====================================
    def set_pipeline_status(
        self,
        status: str
    ):
        """
        Update pipeline status.
        """

        if (
            status
            not in self.VALID_PIPELINE_STATES
        ):

            raise ValueError(
                f"Invalid pipeline "
                f"status: {status}"
            )

        self.state[
            "pipeline_status"
        ] = status

        self._touch()

    # =====================================
    # Current Step
    # =====================================
    def set_current_step(
        self,
        step_name: str,
        phase: str = None
    ):
        """
        Update active step.
        """

        self.state[
            "current_step"
        ] = step_name

        self.state[
            "current_phase"
        ] = phase

        self.state[
            "execution_history"
        ].append({

            "event":
                "step_started",

            "step":
                step_name,

            "phase":
                phase,

            "timestamp":
                datetime.now()
                .isoformat()
        })

        self._touch()

    # =====================================
    # Step Completion
    # =====================================
    def mark_step_completed(
        self,
        step_name: str,
        output: Any = None,
        duration: float = None
    ):
        """
        Mark step successful.
        """

        if (
            step_name
            not in
            self.state[
                "completed_steps"
            ]
        ):

            self.state[
                "completed_steps"
            ].append(step_name)

        # ==============================
        # Store Output
        # ==============================
        if output is not None:

            self.state[
                "step_outputs"
            ][step_name] = output

        # ==============================
        # Timing
        # ==============================
        if duration is not None:

            self.state[
                "step_timings"
            ][step_name] = duration

        # ==============================
        # Execution History
        # ==============================
        self.state[
            "execution_history"
        ].append({

            "event":
                "step_completed",

            "step":
                step_name,

            "timestamp":
                datetime.now()
                .isoformat()
        })

        self._touch()

    # =====================================
    # Step Failure
    # =====================================
    def mark_step_failed(
        self,
        step_name: str,
        error_message: str
    ):
        """
        Mark step failure.
        """

        failure_payload = {

            "step":
                step_name,

            "error":
                error_message,

            "timestamp":
                datetime.now()
                .isoformat()
        }

        self.state[
            "failed_steps"
        ].append(
            failure_payload
        )

        self.state[
            "last_error"
        ] = error_message

        self.state[
            "error_history"
        ].append(
            failure_payload
        )

        self.state[
            "execution_history"
        ].append({

            "event":
                "step_failed",

            "step":
                step_name,

            "timestamp":
                datetime.now()
                .isoformat()
        })

        self._touch()

    # =====================================
    # Retry Tracking
    # =====================================
    def increment_retry(
        self,
        reason: str = ""
    ):
        """
        Increase retry counter.
        """

        self.state[
            "retry_count"
        ] += 1

        retry_payload = {

            "retry_number":
                self.state[
                    "retry_count"
                ],

            "reason":
                reason,

            "timestamp":
                datetime.now()
                .isoformat()
        }

        self.state[
            "retry_history"
        ].append(
            retry_payload
        )

        self.state[
            "execution_history"
        ].append({

            "event":
                "retry_triggered",

            "details":
                retry_payload
        })

        self.set_pipeline_status(
            "retrying"
        )

        self._touch()

    # =====================================
    # Skip Step
    # =====================================
    def skip_step(
        self,
        step_name: str,
        reason: str = ""
    ):
        """
        Mark step skipped.
        """

        self.state[
            "skipped_steps"
        ].append({

            "step":
                step_name,

            "reason":
                reason,

            "timestamp":
                datetime.now()
                .isoformat()
        })

        self._touch()

    # =====================================
    # Checkpoint Creation
    # =====================================
    def create_checkpoint(
        self,
        checkpoint_name: str
    ):
        """
        Create resumable checkpoint.
        """

        checkpoint = {

            "checkpoint_name":
                checkpoint_name,

            "timestamp":
                datetime.now()
                .isoformat(),

            "state_snapshot":
                deepcopy(self.state)
        }

        self.state[
            "checkpoints"
        ].append(
            checkpoint
        )

        self.state[
            "execution_history"
        ].append({

            "event":
                "checkpoint_created",

            "checkpoint":
                checkpoint_name
        })

        self._touch()

    # =====================================
    # Restore Checkpoint
    # =====================================
    def restore_checkpoint(
        self,
        checkpoint_name: str
    ) -> bool:
        """
        Restore previous state.
        """

        for checkpoint in reversed(
            self.state["checkpoints"]
        ):

            if (
                checkpoint[
                    "checkpoint_name"
                ]
                == checkpoint_name
            ):

                self.state = deepcopy(
                    checkpoint[
                        "state_snapshot"
                    ]
                )

                self._touch()

                return True

        return False

    # =====================================
    # Step Output
    # =====================================
    def get_step_output(
        self,
        step_name: str
    ):
        """
        Fetch step output.
        """

        return self.state[
            "step_outputs"
        ].get(step_name)

    # =====================================
    # Full State
    # =====================================
    def get_state(self) -> Dict[str, Any]:
        """
        Return complete state.
        """

        return deepcopy(
            self.state
        )

    # =====================================
    # Execution Summary
    # =====================================
    def get_summary(self) -> Dict[str, Any]:
        """
        Generate concise summary.
        """

        return {

            "query_id":
                self.state[
                    "query_id"
                ],

            "pipeline_status":
                self.state[
                    "pipeline_status"
                ],

            "completed_steps":
                len(
                    self.state[
                        "completed_steps"
                    ]
                ),

            "failed_steps":
                len(
                    self.state[
                        "failed_steps"
                    ]
                ),

            "retry_count":
                self.state[
                    "retry_count"
                ],

            "last_error":
                self.state[
                    "last_error"
                ]
        }

    # =====================================
    # Reset State
    # =====================================
    def reset(self):
        """
        Reset runtime state.
        """

        query_id = self.state[
            "query_id"
        ]

        self.__init__(
            query_id=query_id
        )