"""
document_processor.py

Purpose:
---------
Extract raw text from uploaded documents.

Current Support:
----------------
- TXT
- PDF

Future Support:
---------------
- DOCX
- CSV
- XLSX
"""

from pathlib import Path
from pypdf import PdfReader


class DocumentProcessor:
    """
    Handles text extraction from supported document formats.
    """

    @staticmethod
    def extract_text(file_path: str) -> str:
        """
        Detect file type and extract text.

        Args:
            file_path (str): Path of uploaded document.

        Returns:
            str: Extracted text.
        """

        file_extension = Path(file_path).suffix.lower()

        if file_extension == ".txt":
            return DocumentProcessor._extract_txt(file_path)

        elif file_extension == ".pdf":
            return DocumentProcessor._extract_pdf(file_path)

        raise ValueError(
            f"Unsupported file type: {file_extension}"
        )

    @staticmethod
    def _extract_txt(file_path: str) -> str:
        """
        Extract text from TXT file.
        """

        with open(
            file_path,
            "r",
            encoding="utf-8"
        ) as file:

            return file.read()

    @staticmethod
    def _extract_pdf(file_path: str) -> str:
        """
        Extract text from PDF.

        Args:
            file_path (str): PDF path.

        Returns:
            str: Extracted text.
        """

        reader = PdfReader(file_path)

        pages = []

        for page in reader.pages:

            try:

                text = page.extract_text()

                if text:
                    pages.append(text)

            except Exception as e:

                print(
                    f"Failed to extract page: {e}"
                )

        return "\n".join(pages)