"""
db_store.py

SQLite storage for runs (logs/query_history.db).

Saves each execution, its metrics, gateway events and errors. Nothing
in the application reads these tables back yet; they are a record for
inspection with any SQLite client.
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
    SQLite storage layer.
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
