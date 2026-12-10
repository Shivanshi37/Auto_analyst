"""
db_store.py

Production-grade SQLite persistence layer.

Purpose:
--------
Stores AI pipeline execution history,
metrics, audit records, and analytics data.

Responsibilities:
-----------------
1. Save execution history
2. Store confidence metrics
3. Persist verification data
4. Enable analytics dashboards
5. Support auditing/debugging
6. Track pipeline reliability
7. Store hallucination risk
8. Support observability systems

Why This Matters:
-----------------
File logs are useful for debugging.

Database persistence enables:
- analytics
- dashboards
- reliability tracking
- historical analysis
- audit trails
- monitoring
- performance reporting

This becomes the:
"persistent memory layer"
of the AI runtime.
"""

import threading
import os
import logging
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from typing import Dict, Any, List


logger = logging.getLogger(__name__)


class DatabaseStore:
    """
    Enterprise-grade SQLite storage layer.
    """

    DATABASE_PATH = "logs/query_history.db"

    # ======================================
    # Initialization
    # ======================================
    def __init__(self):
        """
        Initialize database.
        """

        # The logs folder is not in version control, so it may
        # not exist on a fresh clone.
        os.makedirs(
            os.path.dirname(self.DATABASE_PATH),
            exist_ok=True
        )

        # Requests run in worker threads and share this connection,
        # so every transaction takes the lock.
        self._lock = threading.RLock()

        self.connection = sqlite3.connect(
            self.DATABASE_PATH,
            check_same_thread=False
        )

        self.connection.row_factory = (
            sqlite3.Row
        )

        self.cursor = self.connection.cursor()

        self._create_tables()

    # ======================================
    # Context Manager
    # ======================================
    @contextmanager
    def transaction(self):
        """
        Safe database transaction.
        """

        with self._lock:

            try:
                yield
                self.connection.commit()

            except Exception:
                self.connection.rollback()
                raise

    # ======================================
    # Create Tables
    # ======================================
    def _create_tables(self):
        """
        Create database schema.
        """

        with self.transaction():

            # ==============================
            # Executions Table
            # ==============================
            self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS executions (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                query_id TEXT UNIQUE,

                query TEXT,

                generated_response TEXT,

                final_status TEXT,

                confidence_score REAL,

                verification_score REAL,

                hallucination_risk TEXT,

                reliability_score REAL,

                execution_time REAL,

                retry_count INTEGER,

                pipeline_health TEXT,

                provider TEXT,

                created_at TIMESTAMP
            )
            """)

            # ==============================
            # Metrics Table
            # ==============================
            self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS metrics (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                query_id TEXT,

                metric_name TEXT,

                metric_value TEXT,

                created_at TIMESTAMP
            )
            """)

            # ==============================
            # Events Table
            # ==============================
            self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS events (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                query_id TEXT,

                event_name TEXT,

                metadata TEXT,

                created_at TIMESTAMP
            )
            """)

            # ==============================
            # Errors Table
            # ==============================
            self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS errors (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                query_id TEXT,

                error_type TEXT,

                error_message TEXT,

                traceback TEXT,

                created_at TIMESTAMP
            )
            """)

    # ======================================
    # Save Execution
    # ======================================
    def save_execution(
        self,
        query_id: str,
        query: str,
        generated_response: str,
        metrics: Dict[str, Any],
        provider: str = "unknown"
    ):
        """
        Save pipeline execution.
        """

        with self.transaction():

            insert_query = """
            INSERT INTO executions (

                query_id,
                query,
                generated_response,
                final_status,
                confidence_score,
                verification_score,
                hallucination_risk,
                reliability_score,
                execution_time,
                retry_count,
                pipeline_health,
                provider,
                created_at

            )

            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """

            values = (
                query_id,

                query,

                generated_response,

                metrics.get(
                    "final_status"
                ),

                metrics.get(
                    "confidence_score"
                ),

                metrics.get(
                    "verification_score"
                ),

                metrics.get(
                    "hallucination_risk"
                ),

                metrics.get(
                    "reliability_score"
                ),

                metrics.get(
                    "execution_time_seconds"
                ),

                metrics.get(
                    "retry_count"
                ),

                metrics.get(
                    "pipeline_health"
                ),

                provider,

                datetime.now()
                .isoformat()
            )

            self.cursor.execute(
                insert_query,
                values
            )

            logger.debug(
                "Execution stored"
            )

    # ======================================
    # Save Metrics
    # ======================================
    def save_metrics(
        self,
        query_id: str,
        metrics: Dict[str, Any]
    ):
        """
        Save detailed metrics.
        """

        with self.transaction():

            for key, value in (
                metrics.items()
            ):

                self.cursor.execute("""
                INSERT INTO metrics (

                    query_id,
                    metric_name,
                    metric_value,
                    created_at

                )

                VALUES (?, ?, ?, ?)
                """, (
                    query_id,
                    key,
                    json.dumps(value),
                    datetime.now()
                    .isoformat()
                ))

    # ======================================
    # Save Event
    # ======================================
    def save_event(
        self,
        query_id: str,
        event_name: str,
        metadata: Dict[str, Any] = None
    ):
        """
        Save execution event.
        """

        with self.transaction():

            self.cursor.execute("""
            INSERT INTO events (

                query_id,
                event_name,
                metadata,
                created_at

            )

            VALUES (?, ?, ?, ?)
            """, (
                query_id,

                event_name,

                json.dumps(
                    metadata or {}
                ),

                datetime.now()
                .isoformat()
            ))

    # ======================================
    # Save Error
    # ======================================
    def save_error(
        self,
        query_id: str,
        error_type: str,
        error_message: str,
        traceback_data: str = ""
    ):
        """
        Save structured error.
        """

        with self.transaction():

            self.cursor.execute("""
            INSERT INTO errors (

                query_id,
                error_type,
                error_message,
                traceback,
                created_at

            )

            VALUES (?, ?, ?, ?, ?)
            """, (
                query_id,

                error_type,

                error_message,

                traceback_data,

                datetime.now()
                .isoformat()
            ))

    # ======================================
    # Fetch Recent History
    # ======================================
    def fetch_history(
        self,
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Fetch recent executions.
        """

        query = """
        SELECT *
        FROM executions
        ORDER BY created_at DESC
        LIMIT ?
        """

        self.cursor.execute(
            query,
            (limit,)
        )

        rows = self.cursor.fetchall()

        return [
            dict(row)
            for row in rows
        ]

    # ======================================
    # Fetch Failed Runs
    # ======================================
    def fetch_failures(
        self,
        limit: int = 20
    ) -> List[Dict[str, Any]]:
        """
        Fetch failed executions.
        """

        query = """
        SELECT *
        FROM executions
        WHERE final_status != 'success'
        ORDER BY created_at DESC
        LIMIT ?
        """

        self.cursor.execute(
            query,
            (limit,)
        )

        rows = self.cursor.fetchall()

        return [
            dict(row)
            for row in rows
        ]

    # ======================================
    # Pipeline Statistics
    # ======================================
    def get_statistics(
        self
    ) -> Dict[str, Any]:
        """
        Generate analytics summary.
        """

        stats = {}

        # ==============================
        # Total Executions
        # ==============================
        self.cursor.execute("""
        SELECT COUNT(*)
        FROM executions
        """)

        stats["total_executions"] = (
            self.cursor.fetchone()[0]
        )

        # ==============================
        # Success Rate
        # ==============================
        self.cursor.execute("""
        SELECT COUNT(*)
        FROM executions
        WHERE final_status = 'success'
        """)

        success_count = (
            self.cursor.fetchone()[0]
        )

        total = max(
            stats["total_executions"],
            1
        )

        stats["success_rate"] = round(
            success_count / total,
            2
        )

        # ==============================
        # Average Confidence
        # ==============================
        self.cursor.execute("""
        SELECT AVG(confidence_score)
        FROM executions
        """)

        avg_confidence = (
            self.cursor.fetchone()[0]
        )

        stats["average_confidence"] = (
            round(avg_confidence or 0, 2)
        )

        # ==============================
        # Average Execution Time
        # ==============================
        self.cursor.execute("""
        SELECT AVG(execution_time)
        FROM executions
        """)

        avg_execution = (
            self.cursor.fetchone()[0]
        )

        stats[
            "average_execution_time"
        ] = round(
            avg_execution or 0,
            2
        )

        return stats

    # ======================================
    # Cleanup Old Records
    # ======================================
    def cleanup_old_records(
        self,
        days: int = 30
    ):
        """
        Delete old records.
        """

        with self.transaction():

            self.cursor.execute(f"""
            DELETE FROM executions
            WHERE created_at <
            datetime('now', '-{days} day')
            """)

    # ======================================
    # Close Connection
    # ======================================
    def close(self):
        """
        Close database connection.
        """

        self.connection.close()

        logger.info(
            "Database connection closed"
        )