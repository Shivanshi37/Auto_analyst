# app/utils/text_splitter.py

import re


class TextSplitter:

    @staticmethod
    def split_text(
        text: str,
        chunk_size: int = 1000
    ):
        """
        Split text by sentences while
        keeping chunks under chunk_size.
        """

        sentences = re.split(
            r'(?<=[.!?])\s+',
            text
        )

        chunks = []
        current_chunk = ""

        for sentence in sentences:

            if (
                len(current_chunk) + len(sentence)
                <= chunk_size
            ):

                current_chunk += (
                    sentence + " "
                )

            else:

                chunks.append(
                    current_chunk.strip()
                )

                current_chunk = (
                    sentence + " "
                )

        if current_chunk:

            chunks.append(
                current_chunk.strip()
            )

        return chunks