"""
layer3b_context_builder.py

Purpose:
--------
Builds clean, optimized, and grounded
context for LLM generation.

Why Context Building Matters:
-----------------------------
Raw retrieval results are often:
- noisy
- duplicated
- too large
- poorly formatted

LLMs perform significantly better when:
- context is structured
- duplicates are removed
- relevance is preserved
- token usage is optimized

Architecture Flow:
------------------
Retriever
    ↓
Context Builder
    ↓
Prompt Generator
    ↓
LLM

Responsibilities:
-----------------
1. Extract retrieved documents
2. Preserve retrieval ranking
3. Remove duplicate content
4. Limit context size
5. Format context clearly
6. Prepare grounded LLM context

Future Upgrade Ideas:
---------------------
Later this may support:
- token-aware truncation
- contextual compression
- reranked context
- metadata citations
- source attribution
- adaptive prompt building
"""

from typing import List, Dict


class ContextBuilder:
    """
    Handles context preparation for LLMs.

    Goal:
    -----
    Transform retrieval results into
    clean and efficient prompt context.
    """

    @staticmethod
    def build_context(
        retrieved_results: List[Dict],
        max_context_chars: int = 4000
    ) -> str:
        """
        Build optimized LLM context.

        Flow:
        -----
        1. Extract documents
        2. Remove duplicates
        3. Preserve ranking order
        4. Apply size limits
        5. Format clean context

        Args:
            retrieved_results:
                Structured retrieval results

            max_context_chars:
                Maximum context size

        Returns:
            Formatted context string
        """

        # =====================================
        # Empty Retrieval Handling
        # =====================================
        if not retrieved_results:

            return (
                "No relevant context found."
            )

        # =====================================
        # Ordered Deduplication
        # =====================================
        #
        # We preserve retrieval ranking order.
        #
        # Why?
        # ----
        # Higher-ranked documents are usually
        # more relevant.
        #
        seen_documents = set()

        unique_documents = []

        for result in retrieved_results:

            document = result.get(
                "document",
                ""
            ).strip()

            if (
                document
                and document not in seen_documents
            ):

                seen_documents.add(document)

                unique_documents.append({

                    "document": document,

                    "metadata": result.get(
                        "metadata"
                    ),

                    "score": result.get(
                        "score"
                    )
                })

        # =====================================
        # Build Structured Context
        # =====================================
        context_parts = []

        current_size = 0

        for index, item in enumerate(
            unique_documents,
            start=1
        ):

            document = item["document"]

            metadata = item["metadata"]

            # =================================
            # Optional Metadata Formatting
            # =================================
            metadata_text = ""

            if metadata:

                source = metadata.get(
                    "source",
                    "unknown"
                )

                metadata_text = (
                    f"[Source: {source}]\n"
                )

            # =================================
            # Structured Context Block
            # =================================
            formatted_block = (

                f"Document {index}:\n"

                f"{metadata_text}"

                f"{document}"
            )

            # =================================
            # Context Size Limiting
            # =================================
            #
            # Prevent excessive prompt size.
            #
            if (
                current_size
                + len(formatted_block)
                > max_context_chars
            ):

                break

            context_parts.append(
                formatted_block
            )

            current_size += len(
                formatted_block
            )

        # =====================================
        # Final Context Assembly
        # =====================================
        final_context = "\n\n".join(
            context_parts
        )

        return final_context