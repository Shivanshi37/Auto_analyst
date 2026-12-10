"""
text_splitter.py

Splits a document into chunks for embedding.

Chunks are built from whole sentences, up to `chunk_size` characters.
With `overlap` > 0 each chunk starts with the last sentences of the
previous one (up to `overlap` characters), so a fact that sits on a
chunk boundary is complete in at least one chunk.
"""

import re
from typing import List


class TextSplitter:

    @staticmethod
    def split_text(
        text: str,
        chunk_size: int = 1000,
        overlap: int = 0
    ) -> List[str]:
        """Split text into sentence-aligned chunks."""

        sentences = [
            sentence
            for sentence in re.split(r"(?<=[.!?])\s+", text)
            if sentence.strip()
        ]

        chunks: List[str] = []

        # Sentences of the chunk being built.
        current: List[str] = []
        current_length = 0

        for sentence in sentences:

            if current and (
                current_length + len(sentence) > chunk_size
            ):

                chunks.append(" ".join(current).strip())

                # Carry the tail of this chunk into the next one.
                carried: List[str] = []
                carried_length = 0

                for previous in reversed(current):

                    if carried_length + len(previous) > overlap:
                        break

                    carried.insert(0, previous)
                    carried_length += len(previous) + 1

                current = carried
                current_length = carried_length

            current.append(sentence)
            current_length += len(sentence) + 1

        if current:
            chunks.append(" ".join(current).strip())

        return chunks
