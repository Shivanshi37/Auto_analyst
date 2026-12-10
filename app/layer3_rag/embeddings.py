"""
Converts text into dense vector embeddings with a local
SentenceTransformer model. The vectors are used for retrieval and for
similarity checks in verification.
"""

import logging
from functools import lru_cache

from typing import List

from sentence_transformers import (
    SentenceTransformer
)

logger = logging.getLogger(__name__)


class EmbeddingModel:
    """
    Wrapper around SentenceTransformer.

    Callers depend on this class, not on the embedding library, so
    the provider can be replaced here.
    """

    def __init__(
        self,
        model_name: str = "all-MiniLM-L6-v2",
        device: str = "cpu"
    ):
        """
        Load the embedding model.

        `device` is "cpu" or "cuda". The default model,
        all-MiniLM-L6-v2, is small and fast enough to run on CPU.
        """

        self.model_name = model_name

        self.device = device

        logger.info(
            f"Loading embedding model: "
            f"{model_name}"
        )

        try:
            self.model = SentenceTransformer(
                model_name,
                device=device
            )

            logger.info(
                "Embedding model loaded successfully"
            )

        except Exception as error:
            logger.error(
                f"Failed to load embedding model: "
                f"{error}"
            )

            raise

    def generate_embedding(
        self,
        text: str
    ) -> List[float]:
        """Return the embedding of one text as a list of floats."""

        if not text or not text.strip():
            raise ValueError(
                "Input text cannot be empty"
            )

        # Normalized vectors make the dot product equal to cosine
        # similarity.
        embedding = self.model.encode(
            text,
            normalize_embeddings=True
        )

        return embedding.tolist()

    def generate_embedding_numpy(
        self,
        text: str
    ):
        """Return the embedding of one text as a NumPy array."""

        if not text or not text.strip():
            raise ValueError("Input text cannot be empty")

        return self.model.encode(
            text,
            normalize_embeddings=True
        )

    def generate_embeddings(
        self,
        texts: List[str],
        batch_size: int = 32
    ) -> List[List[float]]:
        """
        Generate embeddings for several texts.

        Encoding in batches is much faster than one text at a time.
        """

        if not texts:
            raise ValueError(
                "Input text list cannot be empty"
            )

        # Empty strings are dropped, so the result can be shorter than
        # `texts`.
        cleaned_texts = [
            text.strip()
            for text in texts
            if text and text.strip()
        ]

        if not cleaned_texts:
            raise ValueError(
                "No valid texts provided"
            )

        logger.info(
            f"Generating embeddings for "
            f"{len(cleaned_texts)} texts"
        )

        embeddings = self.model.encode(
            cleaned_texts,
            batch_size=batch_size,
            normalize_embeddings=True
        )

        return embeddings.tolist()


@lru_cache(maxsize=1)
def get_embedding_model() -> EmbeddingModel:
    """
    Return the single shared embedding model.

    Loading the model takes several seconds and a few hundred MB,
    so every component (retriever, ingestion, triangulation) shares
    one instance instead of loading its own copy.
    """

    return EmbeddingModel()
