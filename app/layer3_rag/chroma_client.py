"""
ChromaDB client management: opens the persistent on-disk database
and creates or loads collections, so other modules do not manage the
connection themselves.
"""

import os
import logging

import chromadb
from chromadb.config import Settings

# Telemetry is switched off below, but this ChromaDB version still
# logs an error for every event it would have sent (its telemetry
# code does not match the current posthog library). Silence that.
logging.getLogger("chromadb.telemetry.product.posthog").setLevel(
    logging.CRITICAL
)

logger = logging.getLogger(__name__)


class ChromaClientManager:
    """Initializes ChromaDB and creates or loads collections."""

    def __init__(
        self,
        db_path: str = "data/vector_index"
    ):
        """
        Open the persistent ChromaDB client.

        `db_path` is the directory where the database files are stored;
        embeddings survive a restart.
        """

        self.db_path = db_path

        os.makedirs(
            self.db_path,
            exist_ok=True
        )

        logger.info(
            f"Initializing ChromaDB at: "
            f"{self.db_path}"
        )

        try:
            self.client = chromadb.PersistentClient(
                path=self.db_path,
                # Do not send usage telemetry to a third party.
                settings=Settings(
                    anonymized_telemetry=False
                )
            )

            logger.info(
                "ChromaDB initialized successfully"
            )

        except Exception as error:
            logger.error(
                f"Failed to initialize ChromaDB: "
                f"{error}"
            )

            raise

    def get_collection(
        self,
        collection_name: str = "auto_analyst"
    ):
        """
        Create or load a collection (ChromaDB's equivalent of a table).

        Returns the Chroma collection object.
        """

        logger.info(
            f"Loading collection: "
            f"{collection_name}"
        )

        try:
            collection = (
                self.client.get_or_create_collection(
                    name=collection_name,
                    metadata={
                        # Cosine similarity
                        "hnsw:space": "cosine"
                    }
                )
            )

            logger.info(
                f"Collection ready: "
                f"{collection_name}"
            )

            return collection

        except Exception as error:
            logger.error(
                f"Collection error: {error}"
            )

            raise
