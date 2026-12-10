"""
chroma_client.py

Purpose:
--------
Centralized ChromaDB client management.

Why This Layer Exists:
----------------------
Higher-level systems should NOT directly
manage vector database connections.

This module centralizes:
- database initialization
- persistent storage
- collection creation
- connection management

Benefits:
---------
- cleaner architecture
- easier maintenance
- easier DB migration
- reusable connection logic

Architecture Role:
------------------
Embedding Layer
    ↓
Chroma Client Manager
    ↓
Vector Collections
    ↓
Retriever Layer

Current Database:
-----------------
ChromaDB

Why ChromaDB?
-------------
- lightweight
- beginner-friendly
- local persistent storage
- easy semantic search
- good for RAG systems

Future Upgrade Options:
-----------------------
Later may migrate to:
- Qdrant
- Weaviate
- Pinecone
- Milvus
- Elasticsearch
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


# =====================================
# Logger
# =====================================
#
# Useful for:
# - startup tracing
# - debugging
# - monitoring
#
logger = logging.getLogger(__name__)


class ChromaClientManager:
    """
    Handles ChromaDB initialization
    and collection management.

    Responsibilities:
    -----------------
    - initialize vector DB
    - create/load collections
    - manage persistent storage
    """

    def __init__(
        self,
        db_path: str = "data/vector_index"
    ):
        """
        Initialize persistent ChromaDB client.

        Args:
            db_path:
                Path where vector database
                files are stored.

        Persistent Storage:
        -------------------
        Embeddings survive:
        - server restart
        - crashes
        - redeployment
        """

        self.db_path = db_path

        # =====================================
        # Ensure Database Directory Exists
        # =====================================
        #
        # Creates folder if missing.
        #
        os.makedirs(
            self.db_path,
            exist_ok=True
        )

        logger.info(
            f"Initializing ChromaDB at: "
            f"{self.db_path}"
        )

        # =====================================
        # Initialize Persistent Client
        # =====================================
        #
        # PersistentClient stores vectors
        # on local disk.
        #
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
        Create or load vector collection.

        Collections:
        ------------
        Similar to tables in SQL databases.

        Each collection stores:
        - embeddings
        - documents
        - metadata
        - IDs

        Args:
            collection_name:
                Name of vector collection

        Returns:
            Chroma collection object
        """

        logger.info(
            f"Loading collection: "
            f"{collection_name}"
        )

        try:

            # =================================
            # Create or Load Collection
            # =================================
            #
            # If collection exists:
            # → load existing collection
            #
            # Otherwise:
            # → create new collection
            #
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