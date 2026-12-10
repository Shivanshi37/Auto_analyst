"""
Builds the context string the generator receives.

Takes the retrieved chunks, drops duplicates, and joins them up to a
character limit so the prompt stays inside the model's context size.
"""

from typing import List, Dict


class ContextBuilder:
    """Turns retrieval results into the context string for the LLM."""

    @staticmethod
    def build_context(
        retrieved_results: List[Dict],
        max_context_chars: int = 4000
    ) -> str:
        """
        Build the LLM context from retrieval results.

        Duplicates are removed, ranking order is kept, and chunks are
        added until `max_context_chars` is reached.
        """

        if not retrieved_results:
            return (
                "No relevant context found."
            )

        # Deduplicate in ranking order, so the best chunks come first.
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

        context_parts = []

        current_size = 0

        for index, item in enumerate(
            unique_documents,
            start=1
        ):
            document = item["document"]

            metadata = item["metadata"]

            metadata_text = ""

            if metadata:
                source = metadata.get(
                    "source",
                    "unknown"
                )

                metadata_text = (
                    f"[Source: {source}]\n"
                )

            formatted_block = (
                f"Document {index}:\n"
                f"{metadata_text}"
                f"{document}"
            )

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

        final_context = "\n\n".join(
            context_parts
        )

        return final_context
