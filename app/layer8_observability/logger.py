"""
logger.py

Production-grade structured pipeline logger.

Purpose:
--------
Handles enterprise-grade execution logging
for the AI pipeline.

Responsibilities:
-----------------
1. Structured JSON logging
2. Pipeline execution tracing
3. Error tracking
4. Performance monitoring
5. Daily log rotation
6. Correlation ID tracking
7. Observability support
8. Audit-ready logging

Why This Matters:
-----------------
Production AI systems require:

- debugging visibility
- observability
- audit trails
- latency tracking
- failure tracing
- compliance logging

Without logs:
    failures become invisible

With structured logs:
    full pipeline transparency
"""

import logging
import json
import os
import traceback
from datetime import datetime
from typing import Dict, Any


logger = logging.getLogger(__name__)

class PipelineLogger:
    """
    Enterprise-grade pipeline logger.
    """

    LOG_BASE_PATH = "logs"

    MAX_LOG_SIZE_MB = 10

    # ======================================
    # Create Log Directory
    # ======================================
    @classmethod
    def _create_log_directory(
        cls
    ) -> str:
        """
        Create daily log directory.
        """

        current_date = (
            datetime.now().strftime(
                "%Y-%m-%d"
            )
        )

        log_directory = os.path.join(
            cls.LOG_BASE_PATH,
            current_date
        )

        os.makedirs(
            log_directory,
            exist_ok=True
        )

        return log_directory

    # ======================================
    # Safe JSON Serialization
    # ======================================
    @staticmethod
    def _safe_serialize(
        data: Any
    ):
        """
        Handle non-serializable objects.
        """

        try:

            json.dumps(data)

            return data

        except TypeError:

            return str(data)

    # ======================================
    # File Rotation Check
    # ======================================
    @classmethod
    def _should_rotate_log(
        cls,
        file_path: str
    ) -> bool:
        """
        Detect oversized logs.
        """

        if not os.path.exists(
            file_path
        ):

            return False

        size_mb = (
            os.path.getsize(file_path)
            / (1024 * 1024)
        )

        return (
            size_mb >= cls.MAX_LOG_SIZE_MB
        )

    # ======================================
    # Rotate Log File
    # ======================================
    @staticmethod
    def _rotate_log(
        file_path: str
    ):
        """
        Rotate oversized logs.
        """

        timestamp = (
            datetime.now().strftime(
                "%H%M%S"
            )
        )

        rotated_path = (
            f"{file_path}.{timestamp}.bak"
        )

        os.rename(
            file_path,
            rotated_path
        )

    # ======================================
    # Structured Execution Logging
    # ======================================
    @classmethod
    def log_execution(
        cls,
        query_id: str,
        log_data: Dict[str, Any],
        level: str = "INFO"
    ):
        """
        Save structured execution log.

        Args:
            query_id:
                Unique execution ID

            log_data:
                Pipeline execution data

            level:
                INFO | WARNING | ERROR
        """

        try:

            # ==============================
            # Create Log Directory
            # ==============================
            log_directory = (
                cls._create_log_directory()
            )

            # ==============================
            # File Path
            # ==============================
            file_path = os.path.join(
                log_directory,
                f"{query_id}.jsonl"
            )

            # ==============================
            # Rotate If Oversized
            # ==============================
            if cls._should_rotate_log(
                file_path
            ):

                cls._rotate_log(
                    file_path
                )

            # ==============================
            # Structured Payload
            # ==============================
            structured_log = {
                "query_id": query_id,

                "timestamp": (
                    datetime.now()
                    .isoformat()
                ),

                "log_level": level,

                "pipeline_version":
                    "1.0.0",

                "execution_data":
                    cls._safe_serialize(
                        log_data
                    )
            }

            # ==============================
            # Write JSON
            # ==============================
            # One JSON object per line, appended. Several events can
            # share a query id (request received, result, error); in
            # write mode each one erased the previous.
            with open(
                file_path,
                "a",
                encoding="utf-8"
            ) as file:

                file.write(
                    json.dumps(
                        structured_log,
                        ensure_ascii=False
                    )
                    + "\n"
                )

        except Exception as e:

            # Logging must never break the request it describes.
            logger.warning(
                "Could not write pipeline log: %s",
                e
            )

    # ======================================
    # Error Logging
    # ======================================
    @classmethod
    def log_error(
        cls,
        query_id: str,
        error: Exception,
        context: Dict[str, Any] = None
    ):
        """
        Save structured error logs.
        """

        error_payload = {
            "error_type":
                type(error).__name__,

            "error_message":
                str(error),

            "traceback":
                traceback.format_exc(),

            "context":
                context or {}
        }

        cls.log_execution(
            query_id=query_id,
            log_data=error_payload,
            level="ERROR"
        )

    # ======================================
    # Step Logging
    # ======================================
    @classmethod
    def log_step(
        cls,
        query_id: str,
        step_name: str,
        status: str,
        metadata: Dict[str, Any] = None
    ):
        """
        Log individual pipeline step.
        """

        step_payload = {
            "step_name": step_name,

            "step_status": status,

            "metadata":
                metadata or {},

            "timestamp":
                datetime.now()
                .isoformat()
        }

        cls.log_execution(
            query_id=query_id,
            log_data=step_payload,
            level="INFO"
        )

    # ======================================
    # Metrics Logging
    # ======================================
    @classmethod
    def log_metrics(
        cls,
        query_id: str,
        metrics: Dict[str, Any]
    ):
        """
        Save pipeline metrics.
        """

        metrics_payload = {
            "metrics": metrics,

            "timestamp":
                datetime.now()
                .isoformat()
        }

        cls.log_execution(
            query_id=query_id,
            log_data=metrics_payload,
            level="INFO"
        )