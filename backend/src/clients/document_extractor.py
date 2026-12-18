from io import BytesIO
from pathlib import Path

from docx import Document
from pypdf import PdfReader


class DocumentExtractionError(Exception):
    """Raised when document text extraction fails."""


class DocumentExtractor:
    """Extract text from supported document formats."""

    def extract(
        self,
        filename: str,
        content: bytes,
    ) -> str:
        if not content:
            raise DocumentExtractionError("Document content is empty")

        extension = Path(filename).suffix.lower()

        try:
            if extension == ".pdf":
                text = self._extract_pdf(content)

            if extension == ".docx":
                text = self._extract_docx(content)

            if extension in {".txt", ".md"}:
                text = self._extract_text(content)

            if not text.strip():
                raise DocumentExtractionError(
                    f"No extractable text found in document: {filename}"
                )

            return text.strip()

        except DocumentExtractionError:
            raise
        except Exception as exc:
            raise DocumentExtractionError(
                f"Failed to extract text from {filename}"
            ) from exc

    @staticmethod
    def _extract_pdf(content: bytes) -> str:
        reader = PdfReader(BytesIO(content))
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
        return text.strip()

    @staticmethod
    def _extract_docx(content: bytes) -> str:
        document = Document(BytesIO(content))
        paragraphs = [
            paragraph.text
            for paragraph in document.paragraphs
            if paragraph.text.strip()
        ]
        return "\n".join(paragraphs).strip()

    @staticmethod
    def _extract_text(content: bytes) -> str:
        return content.decode("utf-8-sig").strip()
