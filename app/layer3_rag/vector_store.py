"""
vector_store.py

Purpose:
--------
Provides abstraction layer for vector
database operations.

Why This Layer Exists:
----------------------
Higher-level systems should NOT directly
interact with ChromaDB APIs.

This module centralizes:
- vector insertion
- similarity search
- retrieval formatting
- metadata handling

Benefits:
---------
- cleaner architecture
- easier DB migration
- reusable retrieval interface
- database abstraction

Architecture Role:
------------------
Embeddings
    ↓
Vector Store
    ↓
Retriever
    ↓
LLM Context Builder

Current Database:
-----------------
ChromaDB

Future Upgrade Options:
-----------------------
Later may migrate to:
- Pinecone
- Qdrant
- Weaviate
- Milvus
"""

import logging

import numpy as np

from typing import List, Dict, Optional

from app.layer3_rag.chroma_client import (
    ChromaClientManager
)


# =====================================
# Logger
# =====================================
logger = logging.getLogger(__name__)


class ChromaVectorStore:
    """
    Handles vector database operations.

    Responsibilities:
    -----------------
    - store embeddings
    - perform semantic search
    - manage retrieval formatting
    """

    def __init__(
        self,
        collection_name: str = "auto_analyst"
    ):
        """
        Initialize vector store connection.

        Args:
            collection_name:
                Target vector collection
        """

        logger.info(
            f"Initializing vector store: "
            f"{collection_name}"
        )

        # =====================================
        # Initialize Chroma Client
        # =====================================
        client_manager = ChromaClientManager()

        # =====================================
        # Load/Create Collection
        # =====================================
        self.collection = (
            client_manager.get_collection(
                collection_name
            )
        )

    def add_documents(
        self,
        documents: List[str],
        embeddings: List[List[float]],
        ids: List[str],
        metadatas: Optional[List[Dict]] = None
    ):
        """
        Store documents and embeddings.

        Args:
            documents:
                Original text chunks

            embeddings:
                Vector embeddings

            ids:
                Unique document IDs

            metadatas:
                Optional metadata records

        Metadata Examples:
        ------------------
        {
            "source": "pdf",
            "page": 4,
            "author": "user"
        }
        """

        # =====================================
        # Input Validation
        # =====================================
        if not (
            len(documents)
            == len(embeddings)
            == len(ids)
        ):

            raise ValueError(
                "documents, embeddings, and ids "
                "must have same length"
            )

        logger.info(
            f"Adding {len(documents)} "
            f"documents to vector store"
        )

        try:

            # =================================
            # Insert Documents
            # =================================
            self.collection.add(

                documents=documents,

                embeddings=embeddings,

                ids=ids,

                metadatas=metadatas
            )

            logger.info(
                "Documents added successfully"
            )

        except Exception as error:

            logger.error(
                f"Failed to add documents: "
                f"{error}"
            )

            raise

    def search(
        self,
        query_embedding: List[float],
        top_k: int = 3
    ) -> List[Dict]:
        """
        Perform semantic similarity search.

        Args:
            query_embedding:
                Query vector embedding

            top_k:
                Number of results to retrieve

        Returns:
            Structured retrieval results
        """

        logger.info(
            f"Performing vector search | "
            f"top_k={top_k}"
        )

        try:

            # =================================
            # Query Vector Database
            # =================================
            results = self.collection.query(

                query_embeddings=[
                    query_embedding
                ],

                n_results=top_k
            )

            # =================================
            # Format Results
            # =================================
            #
            # Convert raw Chroma output
            # into clean structured format.
            #
            formatted_results = []

            documents = results.get(
                "documents",
                [[]]
            )[0]

            ids = results.get(
                "ids",
                [[]]
            )[0]

            distances = results.get(
                "distances",
                [[]]
            )[0]

            metadatas = results.get(
                "metadatas",
                [[]]
            )[0]

            for index in range(len(documents)):

                formatted_results.append({

                    "id": ids[index],

                    "document": documents[index],

                    "distance": distances[index],

                    # The collection uses cosine distance,
                    # so similarity = 1 - distance.
                    "score": round(
                        1.0 - float(distances[index]),
                        4
                    ),

                    "metadata": (
                        metadatas[index]
                        if metadatas
                        else None
                    )
                })

            logger.info(
                f"Retrieved "
                f"{len(formatted_results)} "
                f"documents"
            )

            return formatted_results

        except Exception as error:

            logger.error(
                f"Vector search failed: "
                f"{error}"
            )

            raise

    def delete_by_source(
        self,
        source: str
    ) -> None:
        """
        Remove every chunk that came from one source file.

        Called before re-ingesting a file so that uploading the
        same document twice does not leave duplicate chunks.
        """

        self.collection.delete(
            where={"source": source}
        )

    def list_sources(self) -> Dict[str, Dict]:
        """
        Return every indexed document with its chunk count and
        upload time: {source: {"chunks": int, "uploaded_at": float}}.

        `uploaded_at` is 0.0 for documents indexed before upload
        times were recorded.
        """

        metadatas = self.collection.get(
            include=["metadatas"]
        )["metadatas"]

        sources: Dict[str, Dict] = {}

        for metadata in metadatas:

            metadata = metadata or {}

            source = metadata.get("source", "unknown")

            entry = sources.setdefault(
                source,
                {"chunks": 0, "uploaded_at": 0.0}
            )

            entry["chunks"] += 1

            entry["uploaded_at"] = max(
                entry["uploaded_at"],
                float(metadata.get("uploaded_at") or 0.0)
            )

        return sources

    def all_chunks(self) -> List[Dict]:
        """
        Return every chunk in the collection, without scores.

        Used to build the keyword index, which needs the text of
        all chunks.
        """

        results = self.collection.get(
            include=["documents", "metadatas"]
        )

        return [
            {
                "id": chunk_id,
                "document": document,
                "distance": None,
                "score": None,
                "metadata": metadata
            }
            for chunk_id, document, metadata in zip(
                results["ids"],
                results["documents"],
                results["metadatas"]
            )
        ]

    def chunk_ids(self) -> List[str]:
        """Ids of all chunks: a cheap way to see if the index changed."""

        return self.collection.get(include=[])["ids"]

    def similarities(
        self,
        query_embedding: List[float],
        ids: List[str]
    ) -> Dict[str, float]:
        """
        Cosine similarity between the query and the given chunks.

        For chunks that were found by keyword search and therefore
        have no similarity from the vector search.
        """

        if not ids:
            return {}

        results = self.collection.get(
            ids=ids,
            include=["embeddings"]
        )

        query = np.asarray(query_embedding, dtype=float)

        query_norm = float(np.linalg.norm(query)) or 1.0

        scores: Dict[str, float] = {}

        for chunk_id, embedding in zip(
            results["ids"],
            results["embeddings"]
        ):

            vector = np.asarray(embedding, dtype=float)

            norm = float(np.linalg.norm(vector)) or 1.0

            scores[chunk_id] = round(
                float(query @ vector) / (query_norm * norm),
                4
            )

        return scores

    def get_document_chunks(
        self,
        source: str
    ) -> List[Dict]:
        """
        Return all chunks of one document in reading order.

        Same shape as `search` results, but without a similarity
        score, because nothing was compared to a query.
        """

        results = self.collection.get(
            where={"source": source},
            include=["documents", "metadatas"]
        )

        chunks = [
            {
                "id": chunk_id,
                "document": document,
                "distance": None,
                "score": None,
                "metadata": metadata
            }
            for chunk_id, document, metadata in zip(
                results["ids"],
                results["documents"],
                results["metadatas"]
            )
        ]

        chunks.sort(
            key=lambda chunk: (
                (chunk["metadata"] or {})
                .get("chunk_number", 0)
            )
        )

        return chunks

