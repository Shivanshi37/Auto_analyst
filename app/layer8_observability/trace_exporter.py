"""
trace_exporter.py

Purpose:
--------
Exports complete pipeline execution traces.

Responsibilities:
-----------------
1. Export structured execution reports
2. Save full pipeline traces
3. Enable debugging and replay
4. Create portable JSON trace files

Why This Matters:
-----------------
Production AI systems require:
- traceability
- debugging
- auditability
- reproducibility

This module provides complete
execution snapshots.
"""

import logging
import json
import os
from datetime import datetime
from typing import Dict


logger = logging.getLogger(__name__)


class TraceExporter:
    """
    Exports execution traces.
    """

    EXPORT_PATH = "logs/traces"

    @classmethod
    def _ensure_export_directory(cls):
        """
        Create export directory if needed.
        """

        os.makedirs(
            cls.EXPORT_PATH,
            exist_ok=True
        )

    @classmethod
    def export_trace(
        cls,
        query_id: str,
        trace_data: Dict
    ) -> str:
        """
        Export execution trace.

        Args:
            query_id:
                Unique pipeline query ID

            trace_data:
                Full execution trace

        Returns:
            Export file path
        """

        # =====================================
        # Ensure Directory Exists
        # =====================================
        cls._ensure_export_directory()

        # =====================================
        # Add Export Metadata
        # =====================================
        trace_data["trace_metadata"] = {
            "exported_at":
                datetime.now().isoformat(),

            "trace_version":
                "1.0",

            "system":
                "Auto-Analyst"
        }

        # =====================================
        # Export File Path
        # =====================================
        file_path = os.path.join(
            cls.EXPORT_PATH,
            f"{query_id}_trace.json"
        )

        # =====================================
        # Save Trace File
        # =====================================
        with open(
            file_path,
            "w",
            encoding="utf-8"
        ) as file:

            json.dump(
                trace_data,
                file,
                indent=4,
                ensure_ascii=False
            )

        logger.info(
            "Trace exported: %s",
            file_path
        )

        return file_path