"""
document_ingestion.py

Indexes an uploaded file.

Extracts the text, splits it into chunks, embeds them and stores them
in ChromaDB with the file name, chunk number and upload time.
Uploading a file with the same name replaces its earlier chunks.
"""

import os
import time
import uuid
import logging
from typing import Dict, List

from app.service.document_processor import (
    DocumentProcessor
)

from app.utlis.text_splitter import (
    TextSplitter
)

from app.layer3_rag.embeddings import (
    get_embedding_model
)

from app.layer3_rag.vector_store import (
    ChromaVectorStore
)


logger = logging.getLogger(__name__)


class DocumentIngestionService:
    """
    Handles complete document ingestion.
    """

    # Characters per chunk, and how much of the previous chunk each
    # chunk repeats. Measured with eval/retrieval_eval.py: overlap
    # raised Hit@3 because a fact on a chunk boundary is then whole
    # in one chunk.
    CHUNK_SIZE = 1000
    CHUNK_OVERLAP = 200

    def __init__(self):

        self.embedding_model = get_embedding_model()

        self.vector_store = ChromaVectorStore()

    def ingest(
        self,
        file_path: str
    ) -> Dict:
        """
        Complete ingestion pipeline.

        Args:
            file_path:
                Uploaded document path.

        Returns:
            Dictionary containing ingestion statistics.
        """

        logger.info(
            f"Starting ingestion: {file_path}"
        )

        # ====================================
        # Step 1 : Extract Text
        # ====================================
        text = DocumentProcessor.extract_text(
            file_path
        )

        if not text.strip():
            raise ValueError(
                "No text extracted from document."
            )

        # ====================================
        # Step 2 : Chunk Text
        # ====================================
        chunks = TextSplitter.split_text(
            text,
            chunk_size=self.CHUNK_SIZE,
            overlap=self.CHUNK_OVERLAP
        )

        if not chunks:
            raise ValueError(
                "No chunks generated."
            )

        logger.info(
            f"Generated {len(chunks)} chunks."
        )

        # ====================================
        # Step 3 : Generate Embeddings
        # ====================================
        embeddings = (
            self.embedding_model.generate_embeddings(
                chunks
            )
        )

        # ====================================
        # Step 4 : Create IDs
        # ====================================
        ids = [
            str(uuid.uuid4())
            for _ in chunks
        ]

        # The source is the file name, not the server path:
        # it is shown to users and used to group chunks by document.
        source = os.path.basename(file_path)

        # Re-uploading a file replaces its old chunks.
        self.vector_store.delete_by_source(source)

        # ====================================
        # Step 5 : Metadata
        # ====================================
        metadatas: List[Dict] = []

        uploaded_at = time.time()

        for index in range(len(chunks)):

            metadatas.append({

                "source": source,

                # Lets "summarise this document" pick the most
                # recently uploaded file.
                "uploaded_at": uploaded_at,

                "chunk_number": index,

                "total_chunks": len(chunks)
            })

        # ====================================
        # Step 6 : Store in ChromaDB
        # ====================================
        self.vector_store.add_documents(

            documents=chunks,

            embeddings=embeddings,

            ids=ids,

            metadatas=metadatas
        )

        logger.info(
            "Document stored successfully."
        )

        return {

            "status": "success",

            "file_path": file_path,

            "chunks": len(chunks),

            "message": (
                "Document successfully indexed."
            )
        }