"""
embeddings.py

Purpose:
--------
Converts text into dense vector embeddings.

Why Embeddings Matter:
----------------------
Embeddings transform human language
into numerical vector representations.

These vectors enable:
- semantic search
- similarity matching
- RAG systems
- vector databases
- memory retrieval
- clustering
- recommendation systems

Architecture Role:
------------------
User Query / Documents
    ↓
Embedding Model
    ↓
Vector Embeddings
    ↓
Vector Database / Retrieval System

Current Embedding Strategy:
---------------------------
- SentenceTransformer model
- Lightweight local embeddings
- CPU/GPU compatible
- Fast semantic encoding

Future Upgrade Options:
-----------------------
Later this layer may support:
- OpenAI embeddings
- BGE models
- Instructor models
- multilingual embeddings
- hybrid sparse+dense retrieval
- quantized embedding models
"""

import logging
from functools import lru_cache

from typing import List

from sentence_transformers import (
    SentenceTransformer
)


# =====================================
# Logger
# =====================================
#
# Useful for:
# - debugging
# - monitoring
# - performance tracking
#
logger = logging.getLogger(__name__)


class EmbeddingModel:
    """
    Wrapper around SentenceTransformer.

    Responsibilities:
    -----------------
    - load embedding model
    - generate embeddings
    - normalize vectors
    - support batch processing

    Design Benefits:
    ----------------
    Abstracts embedding provider.

    Future providers can replace:
    - SentenceTransformer
    - OpenAI
    - Cohere
    - BGE
    without changing higher layers.
    """

    def __init__(
        self,
        model_name: str = "all-MiniLM-L6-v2",
        device: str = "cpu"
    ):
        """
        Initialize embedding model.

        Args:
            model_name:
                Name of embedding model

            device:
                cpu or cuda

        Default Model:
        ----------------
        all-MiniLM-L6-v2

        Why?
        ----
        - lightweight
        - fast inference
        - low memory usage
        - good semantic quality
        """

        self.model_name = model_name

        self.device = device

        logger.info(
            f"Loading embedding model: "
            f"{model_name}"
        )

        # =====================================
        # Load Embedding Model
        # =====================================
        #
        # This may take time during startup.
        #
        # Model loads into:
        # - CPU memory
        # - GPU VRAM (if cuda)
        #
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
        """
        Generate embedding for single text.

        Flow:
        -----
        1. Validate input
        2. Encode text
        3. Normalize embedding
        4. Convert to Python list

        Args:
            text:
                Input text string

        Returns:
            Dense vector embedding
        """

        # =====================================
        # Validate Input
        # =====================================
        if not text or not text.strip():

            raise ValueError(
                "Input text cannot be empty"
            )

        # =====================================
        # Generate Embedding
        # =====================================
        #
        # normalize_embeddings=True
        # improves cosine similarity search.
        #
        embedding = self.model.encode(

            text,

            normalize_embeddings=True
        )

        # =====================================
        # Convert NumPy → Python List
        # =====================================
        #
        # Useful for:
        # - JSON serialization
        # - APIs
        # - vector DB insertion
        #
        return embedding.tolist()
    
    def generate_embedding_numpy(
        self,
        text: str
    ):
        """
        Return a NumPy embedding.

        Useful for cosine similarity
        and other ML computations.
        """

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
        Generate embeddings for multiple texts.

        Batch processing is significantly faster
        than generating embeddings one-by-one.

        Args:
            texts:
                List of input texts

            batch_size:
                Batch inference size

        Returns:
            List of vector embeddings
        """

        # =====================================
        # Validate Input
        # =====================================
        if not texts:

            raise ValueError(
                "Input text list cannot be empty"
            )

        # Remove empty strings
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

        # =====================================
        # Batch Embedding Generation
        # =====================================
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
